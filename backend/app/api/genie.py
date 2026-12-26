
"""Authenticated Genie chat endpoint."""

from __future__ import annotations

import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

# Make the repository root importable when Uvicorn starts from backend/.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from langchain_core.messages import AIMessage, HumanMessage

from agent.graph import build_genie_graph

from app.api.dependencies import CurrentUser, DbSession
from app.db.models import Conversation, Message, OrderApproval

logger = logging.getLogger(__name__)

router = APIRouter()


class GenieChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID
    message: str = Field(min_length=1, max_length=4000)


class GenieToolEvent(BaseModel):
    tool_call_id: str | None = None
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: Literal["requested", "completed", "error"]
    result: str | None = None


class GenieApprovalSummary(BaseModel):
    approval_id: UUID
    confirmation_id: UUID
    status: str
    preview_snapshot: dict[str, Any]
    requires_additional_confirmation: bool


class GenieChatResponse(BaseModel):
    conversation_id: UUID
    message: str
    tool_events: list[GenieToolEvent]
    approval: GenieApprovalSummary | None = None


def _content_to_text(content: Any) -> str:
    """Convert LangChain message content into displayable text."""

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []

        for block in content:
            if isinstance(block, dict):
                text_value = block.get("text")
                if text_value:
                    parts.append(str(text_value))
            else:
                parts.append(str(block))

        return "\n".join(parts)

    return "" if content is None else str(content)


def _load_chat_history(
    db,
    conversation_id: UUID,
) -> list:
    """Rebuild conversational context from persisted user/assistant messages."""

    rows = db.scalars(
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.role.in_(["user", "assistant"]),
        )
        .order_by(Message.created_at, Message.id)
    ).all()

    history = []

    for row in rows:
        if row.role == "user":
            history.append(HumanMessage(content=row.content))
        elif row.role == "assistant":
            history.append(AIMessage(content=row.content))

    return history


def _collect_tool_events(messages: list) -> list[dict[str, Any]]:
    """Pair LangGraph tool requests with their corresponding tool results."""

    events: list[dict[str, Any]] = []
    events_by_id: dict[str, dict[str, Any]] = {}

    for message in messages:
        message_type = getattr(message, "type", None)

        if message_type == "ai":
            for tool_call in getattr(message, "tool_calls", []) or []:
                call_id = tool_call.get("id")

                event = {
                    "tool_call_id": call_id,
                    "name": tool_call.get("name", "unknown"),
                    "arguments": tool_call.get("args") or {},
                    "status": "requested",
                    "result": None,
                }

                events.append(event)

                if call_id:
                    events_by_id[str(call_id)] = event

        elif message_type == "tool":
            call_id = getattr(message, "tool_call_id", None)
            event = events_by_id.get(str(call_id)) if call_id else None

            if event is None:
                event = {
                    "tool_call_id": call_id,
                    "name": getattr(message, "name", None) or "unknown",
                    "arguments": {},
                    "status": "requested",
                    "result": None,
                }
                events.append(event)

            event["status"] = (
                "error"
                if getattr(message, "status", "success") == "error"
                else "completed"
            )

            result_text = _content_to_text(
                getattr(message, "content", "")
            )
            event["result"] = result_text[:1000] if result_text else None

    return events


@router.post(
    "/chat",
    response_model=GenieChatResponse,
    status_code=status.HTTP_200_OK,
)
async def send_genie_message(
    payload: GenieChatRequest,
    request: Request,
    db: DbSession,
    user: CurrentUser,
) -> GenieChatResponse:
    """Run one authenticated Genie chat turn."""

    # CurrentUser has already validated this bearer token.
    authorization = request.headers.get("authorization", "")
    scheme, _, access_token = authorization.partition(" ")

    if scheme.lower() != "bearer" or not access_token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required.",
        )

    # 1. Find or create a conversation belonging to this user.
    conversation = db.get(Conversation, payload.conversation_id)

    if conversation is not None and conversation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation was not found.",
        )

    if conversation is None:
        conversation = Conversation(
            id=payload.conversation_id,
            user_id=user.id,
            title=payload.message[:160],
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    # 2. Load persisted conversation context.
    history = _load_chat_history(db, conversation.id)

    # 3. Run LangGraph with the authenticated user's token.
    try:
        graph = await build_genie_graph(
            access_token=access_token,
            conversation_id=str(conversation.id),
            user_profile={
                "city": user.city,
                "diet": user.diet,
                "allergens": list(user.allergens or []),
            },
        )

        graph_result = await graph.ainvoke(
            {
                "messages": [
                    *history,
                    HumanMessage(content=payload.message),
                ]
            },
            config={"recursion_limit": 30},
        )

    except Exception:
        db.rollback()
        logger.exception("Genie agent execution failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The Genie agent could not process this message.",
        ) from None

    # 4. Extract only messages generated during this turn.
    all_messages = graph_result.get("messages", [])
    new_messages = all_messages[len(history) + 1:]

    assistant_message = ""

    for message in reversed(new_messages):
        if (
            getattr(message, "type", None) == "ai"
            and not getattr(message, "tool_calls", None)
        ):
            assistant_message = _content_to_text(
                getattr(message, "content", "")
            )
            if assistant_message:
                break

    if not assistant_message:
        assistant_message = "I couldn't generate a response. Please try again."

    tool_events = _collect_tool_events(new_messages)

    # 5. Persist the user message and final assistant response.
    now = datetime.now(timezone.utc)

    try:
        db.add(
            Message(
                conversation_id=conversation.id,
                role="user",
                content=payload.message,
                created_at=now,
            )
        )

        db.add(
            Message(
                conversation_id=conversation.id,
                role="assistant",
                content=assistant_message,
                tool_calls=tool_events,
                created_at=now + timedelta(microseconds=1),
            )
        )

        conversation.updated_at = now + timedelta(microseconds=1)
        db.commit()

    except Exception:
        db.rollback()
        logger.exception("Could not persist Genie conversation messages")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The chat response was generated but could not be saved.",
        ) from None

    # 6. Return the latest approval for this user's conversation, if any.
    approval_record = db.scalar(
        select(OrderApproval)
        .where(
            OrderApproval.conversation_id == conversation.id,
            OrderApproval.user_id == user.id,
        )
        .order_by(OrderApproval.created_at.desc())
        .limit(1)
    )

    approval_summary = None

    if approval_record is not None:
        snapshot = approval_record.preview_snapshot or {}

        approval_summary = GenieApprovalSummary(
            approval_id=approval_record.id,
            confirmation_id=approval_record.confirmation_id,
            status=approval_record.status,
            preview_snapshot=snapshot,
            requires_additional_confirmation=bool(
                snapshot.get("requires_additional_confirmation", False)
            ),
        )

    return GenieChatResponse(
        conversation_id=conversation.id,
        message=assistant_message,
        tool_events=tool_events,
        approval=approval_summary,
    )
