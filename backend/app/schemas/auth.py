"""Authentication and user-profile schemas."""
from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]


def _clean_allergens(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = value.strip().lower()
        if item and item not in seen:
            cleaned.append(item)
            seen.add(item)
    return cleaned


class AuthRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    city: City
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: Decimal = Field(default=Decimal("500.00"), ge=0, le=1_000_000)
    delivery_address: str | None = Field(default=None, max_length=500)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return _clean_allergens(values)

    @model_validator(mode="after")
    def coordinates_must_be_a_pair(self) -> "AuthRegisterRequest":
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("delivery_lat and delivery_lng must be provided together")
        return self


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    city: City | None = None
    diet: Diet | None = None
    allergens: list[str] | None = None
    default_budget: Decimal | None = Field(default=None, ge=0, le=1_000_000)
    delivery_address: str | None = Field(default=None, max_length=500)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str] | None) -> list[str] | None:
        return None if values is None else _clean_allergens(values)

    @model_validator(mode="after")
    def coordinates_must_be_updated_together(self) -> "UserProfileUpdate":
        fields = self.model_fields_set
        if ("delivery_lat" in fields) != ("delivery_lng" in fields):
            raise ValueError("delivery_lat and delivery_lng must be updated together")
        return self


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str | None
    full_name: str | None
    city: str
    diet: str
    allergens: list[str]
    default_budget: Decimal
    delivery_address: str | None
    delivery_lat: float | None
    delivery_lng: float | None


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserResponse


class EvalTokenRequest(BaseModel):
    """Exact profile shape accepted by the competition's test-token endpoint."""
    model_config = ConfigDict(extra="forbid")

    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: City
    budget: Decimal = Field(default=Decimal("500.00"), ge=0, le=1_000_000)

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, values: list[str]) -> list[str]:
        return _clean_allergens(values)


class EvalTokenResponse(BaseModel):
    token: str
