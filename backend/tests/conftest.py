
"""Shared pytest fixtures for Twiggy Genie backend tests."""

import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

# Resolve project directories.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"

# Make backend imports available when pytest runs from project root.
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(PROJECT_ROOT / ".env")

# Import all models so SQLAlchemy registers their tables.
from app.db.base import Base
from app.db.models import Dish, Restaurant, User  # noqa: F401


@pytest.fixture(scope="session")
def test_engine():
    """Create an engine exclusively for the dedicated test database."""

    database_url = os.getenv("TEST_DATABASE_URL", "").strip()

    if not database_url:
        pytest.fail("TEST_DATABASE_URL is missing from the project .env.")

    test_url = make_url(database_url)

    if test_url.drivername != "postgresql+psycopg":
        pytest.fail("Tests require the PostgreSQL psycopg 3 driver.")

    if test_url.database != "twiggy_genie_test":
        pytest.fail(
            "Safety check failed: tests must use twiggy_genie_test."
        )

    if test_url.username != "twiggy_app":
        pytest.fail(
            "Safety check failed: use the twiggy_app database user."
        )

    development_url = os.getenv("DATABASE_URL", "").strip()

    if development_url:
        development_db = make_url(development_url).database
        if development_db == test_url.database:
            pytest.fail(
                "Test database cannot be the development database."
            )

    engine = create_engine(
        test_url,
        pool_pre_ping=True,
    )

    try:
        # Create missing tables without dropping existing tables.
        Base.metadata.create_all(bind=engine)
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(test_engine):
    """
    Provide an isolated database transaction for each test.

    Even if application code commits, the outer transaction is rolled
    back when the test finishes.
    """

    connection = test_engine.connect()
    outer_transaction = connection.begin()

    session = Session(
        bind=connection,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        outer_transaction.rollback()
        connection.close()
