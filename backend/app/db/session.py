"""PostgreSQL engine and per-request SQLAlchemy session dependency."""
from __future__ import annotations

import os
from pathlib import Path
from collections.abc import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Load the repository-root .env even when this module is imported from backend/.
REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is missing. Add it to the repository-root .env file. "
        "Example: postgresql+psycopg://postgres:password@localhost:5432/twiggy_genie"
    )

if not DATABASE_URL.startswith("postgresql+psycopg://"):
    raise RuntimeError(
        "Use the psycopg 3 SQLAlchemy URL format: "
        "postgresql+psycopg://USER:PASSWORD@HOST:PORT/DB_NAME"
    )

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    pool_recycle=1800,
)

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield one database session per FastAPI request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
