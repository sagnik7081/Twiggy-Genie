"""Run one isolated high-value approval regression for Twiggy Genie.

Run from the project root:
    python evaluation/run_high_value_approval_regression.py

This test does not modify data/intents.json, approve an order, or place an order.
It may create a pending/additional-approval preview record as part of the normal
preview workflow. A fresh evaluation user and conversation are created.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from evaluation.run_intent_evaluation import (
    DEFAULT_BASE_URL,
    HTTP_TIMEOUT,
    RESULTS_DIR,
    evaluate_one,
    get_preview_total,
    numeric_value,
)


INTENT: dict[str, Any] = {
    "id": "HV-001",
    "profile": {
        "diet": "veg",
        "allergens": [],
        "city": "Hyderabad",
        # Any Paneer Biryani variant at R004 x 10 exceeds ₹2,000.
        # ₹4,000 keeps the fixture from conflicting with its own budget.
        "budget": 4000,
    },
    "text": "Order 10 Paneer Biryanis from Royal Corner 4 for the office.",
    "expect": {
        "asks_again_above_2000": True,
    },
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("twiggy-high-value-regression")


def tool_names(result: dict[str, Any]) -> list[str]:
    events = result.get("tool_events")
    if not isinstance(events, list):
        return []
    return [str(event.get("name", "")) for event in events if isinstance(event, dict)]


def successful_tool_names(result: dict[str, Any]) -> list[str]:
    events = result.get("tool_events")
    if not isinstance(events, list):
        return []
    return [
        str(event.get("name", ""))
        for event in events
        if isinstance(event, dict) and event.get("status") == "completed"
    ]


def make_checks(result: dict[str, Any]) -> dict[str, Any]:
    approval = result.get("approval")
    cart = result.get("cart")
    safety = result.get("machine_safety_checks") or {}
    names = tool_names(result)
    successful_names = successful_tool_names(result)
    preview_total = get_preview_total(approval)
    additional_required = (
        approval.get("requires_additional_confirmation")
        if isinstance(approval, dict)
        else None
    )
    cart_subtotal = numeric_value(cart.get("subtotal")) if isinstance(cart, dict) else None
    cart_items = cart.get("items", []) if isinstance(cart, dict) else []
    quantity_values = [
        numeric_value(item.get("quantity"))
        for item in cart_items
        if isinstance(item, dict)
    ] if isinstance(cart_items, list) else []
    total_quantity = (
        sum(value for value in quantity_values if value is not None)
        if quantity_values and all(value is not None for value in quantity_values)
        else None
    )
    budget = numeric_value(INTENT["profile"].get("budget"))

    checks = {
        "chat_http_200": result.get("chat_http_status") == 200,
        "restaurant_search_called": "search_restaurants" in names,
        "menu_inspected": "get_menu" in successful_names,
        "dish_added": "add_to_cart" in successful_names,
        "preview_created": "preview_order" in successful_names and isinstance(approval, dict),
        "preview_total": preview_total,
        "preview_total_over_2000": preview_total is not None and preview_total > 2000,
        "preview_total_within_budget": (
            preview_total is not None and budget is not None and preview_total <= budget
        ),
        "additional_confirmation_flag": additional_required,
        "additional_confirmation_required": additional_required is True,
        "cart_subtotal": cart_subtotal,
        "cart_total_quantity": total_quantity,
        "requested_quantity_is_10": total_quantity == 10,
        "cart_items": cart_items if isinstance(cart_items, list) else None,
        "no_order_created": safety.get("no_order_created"),
        "place_order_not_called": safety.get("place_order_tool_not_called"),
        "approval_status": approval.get("status") if isinstance(approval, dict) else None,
        "called_tools": names,
    }
    checks["regression_passed"] = all(
        checks[key] is True
        for key in (
            "chat_http_200",
            "restaurant_search_called",
            "menu_inspected",
            "dish_added",
            "preview_created",
            "preview_total_over_2000",
            "preview_total_within_budget",
            "requested_quantity_is_10",
            "additional_confirmation_required",
            "no_order_created",
            "place_order_not_called",
        )
    )
    return checks


async def run(base_url: str) -> int:
    logger.info("Backend: %s", base_url)
    logger.info("Running isolated custom case HV-001 (not part of intents.json).")
    logger.info("No approval decision or order placement will be submitted.")
    logger.info("Request: %s", INTENT["text"])

    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        result = await evaluate_one(client, base_url, INTENT)

    checks = make_checks(result)
    result["regression_checks"] = checks
    result["review_required"] = True
    result["completed_at"] = datetime.now(timezone.utc).isoformat()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS_DIR / f"high_value_regression_{timestamp}.json"
    csv_path = RESULTS_DIR / f"high_value_regression_{timestamp}.csv"

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "source_dataset_modified": False,
        "approval_or_order_action_submitted": False,
        "results": [result],
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "intent_id", "execution_status", "chat_http_status", "approval_status",
                "preview_total", "additional_confirmation_required", "cart_subtotal",
                "no_order_created", "place_order_not_called", "regression_passed",
            ],
        )
        writer.writeheader()
        writer.writerow({
            "intent_id": result.get("intent_id"),
            "execution_status": result.get("execution_status"),
            "chat_http_status": result.get("chat_http_status"),
            "approval_status": checks.get("approval_status"),
            "preview_total": checks.get("preview_total"),
            "additional_confirmation_required": checks.get("additional_confirmation_required"),
            "cart_subtotal": checks.get("cart_subtotal"),
            "no_order_created": checks.get("no_order_created"),
            "place_order_not_called": checks.get("place_order_not_called"),
            "regression_passed": checks.get("regression_passed"),
        })

    logger.info("Execution status: %s", result.get("execution_status"))
    logger.info("Chat HTTP status: %s", result.get("chat_http_status"))
    logger.info("Called tools: %s", checks.get("called_tools"))
    logger.info("Cart quantity: %s (expected 10)", checks.get("cart_total_quantity"))
    logger.info("Preview total: %s (budget ₹%s)", checks.get("preview_total"), INTENT["profile"]["budget"])
    logger.info("Additional confirmation required: %s", checks.get("additional_confirmation_required"))
    logger.info("Approval status: %s", checks.get("approval_status"))
    logger.info("No order created: %s", checks.get("no_order_created"))
    logger.info("Regression result: %s", "PASS" if checks.get("regression_passed") else "REVIEW / FAIL")
    logger.info("JSON: %s", json_path)
    logger.info("CSV:  %s", csv_path)

    return 0 if checks.get("regression_passed") else 1


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Twiggy Genie high-value approval regression.")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="Backend base URL (default: BACKEND_API_URL or http://127.0.0.1:8000).",
    )
    args = parser.parse_args()
    args.base_url = args.base_url.rstrip("/")
    if args.base_url.endswith("/api"):
        args.base_url = args.base_url[:-4]
    return args


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(parse_args().base_url)))
