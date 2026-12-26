"""Registration, login and authenticated profile endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, DbSession
from app.core.security import (
    create_access_token,
    hash_password,
    validate_jwt_configuration,
    verify_password,
)
from app.db.models import Cart, Restaurant, User
from app.schemas.auth import (
    AuthRegisterRequest,
    AuthResponse,
    LoginRequest,
    UserProfileUpdate,
    UserResponse,
)

router = APIRouter()


def _city_center(db: Session, city: str) -> tuple[float, float]:
    """Use the mean restaurant coordinates as a deterministic city-level fallback."""
    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
            Restaurant.city == city
        )
    ).one()
    if lat is None or lng is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"No restaurant coordinates are available for city: {city}",
        )
    return float(lat), float(lng)


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: AuthRegisterRequest, db: DbSession) -> AuthResponse:
    validate_jwt_configuration()
    existing = db.scalar(
        select(User).where(func.lower(User.email) == str(payload.email).lower())
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    if payload.delivery_lat is None or payload.delivery_lng is None:
        delivery_lat, delivery_lng = _city_center(db, payload.city)
    else:
        delivery_lat, delivery_lng = payload.delivery_lat, payload.delivery_lng

    user = User(
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
        delivery_address=payload.delivery_address,
        delivery_lat=delivery_lat,
        delivery_lng=delivery_lng,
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

    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: DbSession) -> AuthResponse:
    user = db.scalar(
        select(User).where(func.lower(User.email) == str(payload.email).lower())
    )
    # Evaluation-created users intentionally have no email/password and cannot log in.
    if user is None or user.password_hash is None or not verify_password(
        payload.password, user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
def read_my_profile(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    payload: UserProfileUpdate,
    user: CurrentUser,
    db: DbSession,
) -> UserResponse:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return UserResponse.model_validate(user)

    new_city = updates.get("city")
    if new_city and new_city != user.city and not {
        "delivery_lat",
        "delivery_lng",
    }.issubset(updates):
        user.delivery_lat, user.delivery_lng = _city_center(db, new_city)

    for field, value in updates.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)
