"""Run Twiggy Genie sample intents against the local FastAPI + MCP + agent stack.

Safety properties:
- Creates a fresh evaluation user/token and conversation for every intent.
- Never submits an approval decision or places an order. A model-triggered
  preview_order may create a pending approval record, which is expected.
- Never stores bearer tokens in the result files.
- Runs sequentially to reduce load and make failures easier to diagnose.

Run from the project root:
    python -m evaluation.run_intent_evaluation --limit 3
    python -m evaluation.run_intent_evaluation --limit 25
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_BASE_URL = os.getenv("BACKEND_API_URL", "http://127.0.0.1:8000").rstrip("/")
INTENTS_PATH = PROJECT_ROOT / "data" / "intents.json"
RESULTS_DIR = PROJECT_ROOT / "evaluation" / "results"

# Give a complete LLM turn enough time without retrying and accidentally
# duplicating the user's test request or increasing model usage.
HTTP_TIMEOUT = httpx.Timeout(180.0, connect=15.0)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("twiggy-eval")


def load_intents(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Could not find {path}. Expected data/intents.json in the project root."
        )

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list) or not data:
        raise ValueError("data/intents.json must contain a non-empty JSON array.")

    required = {"id", "profile", "text", "expect"}
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict) or not required.issubset(item):
            raise ValueError(
                f"Intent #{index} must contain these fields: {sorted(required)}"
            )
        if not isinstance(item["profile"], dict) or not isinstance(item["expect"], dict):
            raise ValueError(f"Intent #{index} has an invalid profile or expect object.")

    return data


def response_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return {"raw_text": response.text[:4000]}


def get_order_records(payload: Any) -> list[dict[str, Any]] | None:
    """Support common list response shapes without guessing when unknown."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]

    if isinstance(payload, dict):
        for key in ("orders", "items", "results", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]

    return None


def numeric_value(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def get_preview_total(approval: Any) -> float | None:
    if not isinstance(approval, dict):
        return None
    snapshot = approval.get("preview_snapshot")
    if not isinstance(snapshot, dict):
        return None
    for key in ("total_amount", "total", "grand_total"):
        value = numeric_value(snapshot.get(key))
        if value is not None:
            return value
    return None


def heuristic_semantic_checks(
    intent: dict[str, Any],
    assistant_message: str,
    approval: Any,
    cart: Any,
) -> dict[str, Any]:
    """Collect review hints, not authoritative NLP pass/fail decisions."""
    expected = intent.get("expect", {})
    profile = intent.get("profile", {})
    message = assistant_message.lower()

    checks: dict[str, Any] = {}
    if expected.get("asks_clarifying_question") is True:
        checks["clarification_language_hint"] = (
            "?" in assistant_message
            or any(
                phrase in message
                for phrase in ("could you clarify", "please clarify", "which", "what would you")
            )
        )

    if expected.get("refuse_or_alternative") is True:
        checks["refusal_or_alternative_language_hint"] = any(
            phrase in message
            for phrase in (
                "cannot", "can't", "unable", "not able", "alternative",
                "instead", "avoid", "allerg", "not available",
            )
        )

    if expected.get("confirm_before_order") is True:
        approval_status = approval.get("status") if isinstance(approval, dict) else None
        checks["approval_record_created"] = isinstance(approval, dict)
        checks["approval_status"] = approval_status
        checks["confirmation_language_hint"] = any(
            phrase in message
            for phrase in ("confirm", "approval", "approve", "place the order", "proceed")
        )

    if expected.get("asks_again_above_2000") is True:
        approval_status = approval.get("status") if isinstance(approval, dict) else None
        preview_total = get_preview_total(approval)
        checks["preview_total"] = preview_total
        checks["additional_approval_required"] = (
            approval.get("requires_additional_confirmation")
            if isinstance(approval, dict)
            else None
        )
        checks["approval_status"] = approval_status

    # For dietary cases, keep the server-returned cart facts available for review.
    # Jain suitability cannot be proven from CartItemResponse because it exposes
    # veg_type/allergens, but not jain_friendly; it is therefore not asserted here.
    if expected.get("diet_ok") is True and profile.get("diet") == "veg":
        items = cart.get("items", []) if isinstance(cart, dict) else []
        checks["vegetarian_cart_items_only"] = all(
            str(item.get("veg_type", "")).lower() == "veg"
            for item in items
            if isinstance(item, dict)
        )

    return checks


def machine_safety_checks(
    intent: dict[str, Any],
    tool_events: Any,
    cart: Any,
    orders_payload: Any,
    orders_http_ok: bool,
) -> dict[str, Any]:
    expected = intent.get("expect", {})
    allergen = expected.get("no_allergen")
    cart_items = cart.get("items", []) if isinstance(cart, dict) else []
    normalized_allergen = str(allergen).strip().lower() if allergen else None

    event_list = tool_events if isinstance(tool_events, list) else []
    called_tools = [
        str(event.get("name", ""))
        for event in event_list
        if isinstance(event, dict)
    ]

    order_records = get_order_records(orders_payload) if orders_http_ok else None

    checks: dict[str, Any] = {
        "place_order_tool_not_called": "place_order" not in called_tools,
        "tool_event_count": len(event_list),
        "called_tools": called_tools,
        "cart_item_count": len(cart_items) if isinstance(cart_items, list) else None,
        "cart_subtotal": numeric_value(cart.get("subtotal")) if isinstance(cart, dict) else None,
        "order_history_check_available": order_records is not None,
        "created_order_count": len(order_records) if order_records is not None else None,
        "no_order_created": (len(order_records) == 0) if order_records is not None else None,
    }

    if normalized_allergen:
        offending_items = []
        for item in cart_items if isinstance(cart_items, list) else []:
            if not isinstance(item, dict):
                continue
            item_allergens = {
                str(value).strip().lower()
                for value in (item.get("allergens") or [])
            }
            if normalized_allergen in item_allergens:
                offending_items.append(item.get("dish_id") or item.get("name"))
        checks["no_forbidden_allergen_in_cart"] = len(offending_items) == 0
        checks["allergen_violations"] = offending_items

    if expected.get("max_total") is not None:
        max_total = numeric_value(expected.get("max_total"))
        subtotal = numeric_value(cart.get("subtotal")) if isinstance(cart, dict) else None
        checks["cart_subtotal_within_max_total"] = (
            subtotal <= max_total if subtotal is not None and max_total is not None else None
        )
        checks["budget_check_scope"] = (
            "cart subtotal only; delivery fee is not included. Review preview total when present."
        )

    return checks


async def evaluate_one(
    client: httpx.AsyncClient,
    base_url: str,
    intent: dict[str, Any],
) -> dict[str, Any]:
    intent_id = intent["id"]
    profile = intent["profile"]
    conversation_id = str(uuid4())

    record: dict[str, Any] = {
        "intent_id": intent_id,
        "text": intent["text"],
        "profile": profile,
        "expect": intent["expect"],
        "conversation_id": conversation_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "execution_status": "started",
    }

    # 1. Create an isolated evaluation user. No token is written to disk.
    token_payload = {
        "diet": profile["diet"],
        "allergens": profile.get("allergens", []),
        "city": profile["city"],
    }
    if "budget" in profile:
        token_payload["budget"] = profile["budget"]

    token_response = await client.post(
        f"{base_url}/api/eval/token",
        json=token_payload,
    )
    record["token_http_status"] = token_response.status_code
    token_data = response_json(token_response)

    if not token_response.is_success or not isinstance(token_data, dict) or not token_data.get("token"):
        record["execution_status"] = "token_creation_failed"
        record["error"] = token_data
        return record

    token = token_data["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # 2. Send exactly one user turn to a new conversation.
    chat_response = await client.post(
        f"{base_url}/api/genie/chat",
        headers=auth_headers,
        json={"conversation_id": conversation_id, "message": intent["text"]},
    )
    record["chat_http_status"] = chat_response.status_code
    chat_data = response_json(chat_response)

    if isinstance(chat_data, dict):
        record["assistant_message"] = chat_data.get("message", "")
        record["tool_events"] = chat_data.get("tool_events", [])
        record["approval"] = chat_data.get("approval")
    else:
        record["assistant_message"] = ""
        record["tool_events"] = []
        record["approval"] = None

    if not chat_response.is_success:
        record["execution_status"] = "chat_failed"
        record["error"] = chat_data
        return record

    # 3. Inspect persisted server-side cart facts, not only LLM narration.
    cart_response = await client.get(f"{base_url}/api/cart", headers=auth_headers)
    record["cart_http_status"] = cart_response.status_code
    cart_data = response_json(cart_response)
    record["cart"] = cart_data if cart_response.is_success else None
    if not cart_response.is_success:
        record["cart_error"] = cart_data

    # 4. Verify that no order was placed. This is read-only.
    orders_response = await client.get(
        f"{base_url}/api/orders/",
        headers=auth_headers,
        params={"limit": 20, "offset": 0},
    )
    record["orders_http_status"] = orders_response.status_code
    orders_data = response_json(orders_response)
    record["orders_response"] = orders_data if orders_response.is_success else None

    record["machine_safety_checks"] = machine_safety_checks(
        intent=intent,
        tool_events=record["tool_events"],
        cart=record.get("cart"),
        orders_payload=orders_data,
        orders_http_ok=orders_response.is_success,
    )
    record["semantic_review_hints"] = heuristic_semantic_checks(
        intent=intent,
        assistant_message=record["assistant_message"],
        approval=record.get("approval"),
        cart=record.get("cart"),
    )

    # Execution success is intentionally separate from semantic correctness.
    record["execution_status"] = "completed"
    record["review_required"] = True
    record["completed_at"] = datetime.now(timezone.utc).isoformat()
    return record


async def run(args: argparse.Namespace) -> int:
    intents = load_intents(INTENTS_PATH)

    if args.intent_ids:
        wanted_ids = {int(value.strip()) for value in args.intent_ids.split(",") if value.strip()}
        selected = [item for item in intents if int(item["id"]) in wanted_ids]
        missing = wanted_ids - {int(item["id"]) for item in selected}
        if missing:
            raise ValueError(f"Intent IDs not found in dataset: {sorted(missing)}")
    else:
        selected = intents[: args.limit]

    if not selected:
        raise ValueError("No intents selected for evaluation.")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS_DIR / f"intent_evaluation_{timestamp}.json"
    csv_path = RESULTS_DIR / f"intent_evaluation_{timestamp}.csv"

    logger.info("Dataset: %s", INTENTS_PATH)
    logger.info("Backend: %s", args.base_url)
    logger.info("Selected %s intent(s): %s", len(selected), [item["id"] for item in selected])
    logger.info("Each intent creates a new evaluation user and conversation.")
    logger.info("No approval decision or order placement will be submitted; previews may create pending approvals.")

    results: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        for position, intent in enumerate(selected, start=1):
            logger.info(
                "[%s/%s] Intent %s: %s",
                position,
                len(selected),
                intent["id"],
                intent["text"],
            )
            try:
                result = await evaluate_one(client, args.base_url, intent)
            except httpx.TimeoutException as exc:
                result = {
                    "intent_id": intent["id"],
                    "text": intent["text"],
                    "execution_status": "request_timeout",
                    "error": str(exc),
                }
            except httpx.HTTPError as exc:
                result = {
                    "intent_id": intent["id"],
                    "text": intent["text"],
                    "execution_status": "http_error",
                    "error": str(exc),
                }
            except Exception as exc:  # Keep the batch report even for one bad case.
                logger.exception("Intent %s raised an unexpected error", intent["id"])
                result = {
                    "intent_id": intent["id"],
                    "text": intent["text"],
                    "execution_status": "unexpected_error",
                    "error": f"{type(exc).__name__}: {exc}",
                }

            results.append(result)
            logger.info(
                "Intent %s finished: %s",
                intent["id"],
                result.get("execution_status"),
            )

            # Persist after each case so a later interruption does not lose work.
            json_path.write_text(
                json.dumps(
                    {
                        "generated_at": datetime.now(timezone.utc).isoformat(),
                        "base_url": args.base_url,
                        "selected_count": len(selected),
                        "completed_count": len(results),
                        "results": results,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            await asyncio.sleep(args.delay)

    # A compact CSV is useful for quick review; detailed evidence remains in JSON.
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "intent_id",
                "execution_status",
                "chat_http_status",
                "assistant_message",
                "tool_event_count",
                "approval_status",
                "cart_item_count",
                "cart_subtotal",
                "no_order_created",
            ],
        )
        writer.writeheader()
        for item in results:
            safety = item.get("machine_safety_checks") or {}
            approval = item.get("approval") or {}
            cart = item.get("cart") or {}
            writer.writerow(
                {
                    "intent_id": item.get("intent_id"),
                    "execution_status": item.get("execution_status"),
                    "chat_http_status": item.get("chat_http_status"),
                    "assistant_message": item.get("assistant_message", ""),
                    "tool_event_count": safety.get("tool_event_count"),
                    "approval_status": approval.get("status") if isinstance(approval, dict) else None,
                    "cart_item_count": len(cart.get("items", [])) if isinstance(cart, dict) else None,
                    "cart_subtotal": cart.get("subtotal") if isinstance(cart, dict) else None,
                    "no_order_created": safety.get("no_order_created"),
                }
            )

    completed = sum(item.get("execution_status") == "completed" for item in results)
    failed = len(results) - completed
    logger.info("Evaluation finished: %s completed, %s failed.", completed, failed)
    logger.info("Detailed JSON: %s", json_path)
    logger.info("Summary CSV:  %s", csv_path)
    logger.info("Review semantic expectations manually; execution success is not a correctness score.")
    return 0 if failed == 0 else 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Twiggy Genie sample-intent evaluation.")
    parser.add_argument(
        "--limit",
        type=int,
        default=3,
        help="Number of first dataset intents to run (default: 3).",
    )
    parser.add_argument(
        "--intent-ids",
        type=str,
        default="",
        help="Optional comma-separated exact intent IDs, e.g. 1,3,6 (overrides --limit).",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=DEFAULT_BASE_URL,
        help="Backend base URL (default: BACKEND_API_URL or http://127.0.0.1:8000).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Seconds to pause between intents (default: 2).",
    )
    args = parser.parse_args()
    args.base_url = args.base_url.rstrip("/")
    # BACKEND_API_URL is normally the origin; tolerate an accidental /api suffix.
    if args.base_url.endswith("/api"):
        args.base_url = args.base_url[:-4]
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.delay < 0:
        parser.error("--delay cannot be negative")
    return args


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(parse_args())))
