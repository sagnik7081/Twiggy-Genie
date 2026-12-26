"""Password hashing and JWT creation/verification shared by REST and MCP."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import jwt
from dotenv import load_dotenv
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

# Load the repository-root .env regardless of the current working directory.
REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "twiggy-genie"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
_password_hash = PasswordHash.recommended()


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if len(secret) < 32 or secret.lower() in {
        "replace-with-a-long-random-secret",
        "changeme",
        "secret",
    }:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing or too short. Generate a random 32-byte secret "
            "and set it in the repository-root .env file."
        )
    return secret


def validate_jwt_configuration() -> None:
    """Fail early when an endpoint is called without a production-grade JWT secret."""
    _jwt_secret()


def hash_password(password: str) -> str:
    """Hash a password using pwdlib's recommended Argon2 configuration."""
    return _password_hash.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Return whether a plaintext password matches its stored hash."""
    return _password_hash.verify(plain_password, password_hash)


def create_access_token(user_id: UUID | str) -> str:
    """Create a signed bearer token accepted by the REST and MCP layers."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": expires_at,
        "token_type": "access",
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> UUID:
    """Validate a Twiggy access token and return its user UUID."""
    payload = jwt.decode(
        token,
        _jwt_secret(),
        algorithms=[JWT_ALGORITHM],
        issuer=JWT_ISSUER,
        options={"require": ["exp", "iat", "sub", "iss"]},
    )
    if payload.get("token_type") != "access":
        raise InvalidTokenError("Token is not an access token")
    try:
        return UUID(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidTokenError("Invalid token subject") from exc
