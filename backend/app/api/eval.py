"""Competition-required endpoint for issuing fresh evaluation users/tokens."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.api.dependencies import DbSession
from app.core.security import create_access_token, validate_jwt_configuration
from app.db.models import Cart, Restaurant, User
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse

router = APIRouter()


@router.post("/token", response_model=EvalTokenResponse)
def create_evaluation_token(payload: EvalTokenRequest, db: DbSession) -> EvalTokenResponse:
    """Create a new profile for every call and return its bearer token."""
    validate_jwt_configuration()
    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
            Restaurant.city == payload.city
        )
    ).one()
    if lat is None or lng is None:
        # This should only happen if the catalog was not seeded for the supplied city.
        raise HTTPException(
            status_code=422,
            detail=f"No restaurant coordinates are available for city: {payload.city}",
        )

    user = User(
        email=None,
        password_hash=None,
        full_name=None,
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.budget,
        delivery_address=None,
        # Evaluation profiles provide only a city. This city-centre approximation
        # gives ETA calculations deterministic coordinates without inventing an address.
        delivery_lat=float(lat),
        delivery_lng=float(lng),
    )
    try:
        db.add(user)
        db.flush()
        db.add(Cart(user_id=user.id))
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        raise

    return EvalTokenResponse(token=create_access_token(user.id))
