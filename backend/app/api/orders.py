"""Order preview endpoint. Placing an order is implemented in the next milestone."""
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.dependencies import CurrentUser, DbSession

from app.schemas.orders import (
    OrderApprovalCreateRequest,
    OrderApprovalDecisionRequest,
    OrderApprovalResponse,
    OrderCancelResponse,
    OrderListResponse,
    OrderPreviewResponse,
    OrderResponse,
    PlaceOrderRequest,
)

from app.services.orders import (
    cancel_order,
    list_orders,
    place_order,
    preview_order,
    track_order,
)

from app.services.approvals import (
    create_order_approval,
    record_additional_approval,
    record_primary_approval,
)

router = APIRouter()


@router.post(
    "/preview",
    response_model=OrderPreviewResponse,
    summary="Preview Order",
    description=(
        "Validate the authenticated user's cart and return a short-lived confirmation ID. "
        "This endpoint never places an order."
    ),
)
def create_order_preview(user: CurrentUser, db: DbSession) -> OrderPreviewResponse:
    return preview_order(db, user)



@router.post(
    "/place",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place Order",
    description=(
        "Place an order using a valid, unexpired, unused confirmation ID from preview_order. "
        "The Genie/MCP agent must call this only after the user explicitly approves the preview. "
        "For totals above ₹2,000, additional_confirmation must also be true."
    ),
)
def create_order(
    payload: PlaceOrderRequest,
    user: CurrentUser,
    db: DbSession,
) -> OrderResponse:
    return place_order(db, user, payload)


@router.get(
    "/",
    response_model=OrderListResponse,
    summary="Get Order History",
    description=(
        "Return the authenticated user's order history, newest first. "
        "Supports pagination using limit and offset."
    ),
)
def get_order_history(
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> OrderListResponse:
    return list_orders(
        db=db,
        user=user,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    summary="Track Order",
    description=(
        "Return the authenticated user's order and status history. The simulator advances "
        "time-due lifecycle stages when this endpoint is polled."
    ),
)
def get_order_status(
    order_id: UUID,
    user: CurrentUser,
    db: DbSession,
) -> OrderResponse:
    return track_order(db, user, order_id)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderCancelResponse,
    summary="Cancel Order",
    description="Cancel an order while it is still PLACED or ACCEPTED.",
)
def cancel_existing_order(
    order_id: UUID,
    user: CurrentUser,
    db: DbSession,
) -> OrderCancelResponse:
    return cancel_order(db, user, order_id)


# ---------------------------------------------------------------------------
# M4: Persistent user approval endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/approvals",
    response_model=OrderApprovalResponse,
    summary="Create Order Approval",
    description=(
        "Create a persistent approval record from an existing "
        "backend-generated order preview."
    ),
)
def create_approval(
    payload: OrderApprovalCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> OrderApprovalResponse:
    return create_order_approval(
        db=db,
        user=user,
        confirmation_id=payload.confirmation_id,
        conversation_id=payload.conversation_id,
    )


@router.post(
    "/approvals/{approval_id}/primary",
    response_model=OrderApprovalResponse,
    summary="Record Primary Order Approval",
)
def approve_order_primary(
    approval_id: UUID,
    payload: OrderApprovalDecisionRequest,
    user: CurrentUser,
    db: DbSession,
) -> OrderApprovalResponse:
    return record_primary_approval(
        db=db,
        user=user,
        approval_id=approval_id,
        approved=payload.approved,
    )


@router.post(
    "/approvals/{approval_id}/additional",
    response_model=OrderApprovalResponse,
    summary="Record Additional Order Approval",
)
def approve_order_additional(
    approval_id: UUID,
    payload: OrderApprovalDecisionRequest,
    user: CurrentUser,
    db: DbSession,
) -> OrderApprovalResponse:
    return record_additional_approval(
        db=db,
        user=user,
        approval_id=approval_id,
        approved=payload.approved,
    )