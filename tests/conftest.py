"""Shared test setup: one in-memory engine, one session override, one client.

Both test files share the same app object, so the engine and the session
override live here exactly once. The recipes seed runs once per session.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

# The auth graph is built at import time in main.py; the tests need a JWT
# secret configured, or the auth routes answer 503. Test-only value: it
# never leaves this process.
os.environ.setdefault("PETITEDEX_JWT_SECRET", "test-only-jwt-secret-for-pytest")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from dependencies.database import get_engine, get_session
from main import app
from services.seed_recipes import seed_recipes

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SQLModel.metadata.create_all(test_engine)


def get_test_engine():
    yield test_engine


def get_test_session():
    with Session(test_engine) as session:
        yield session


# Overrides are set before the client fixture enters TestClient: FastAPI
# looks up lifespan dependencies at startup, so the engine override must
# already be in place then. With it, the startup dependency (tables +
# seed) runs against the test engine and the tests never touch the real
# database file.
app.dependency_overrides[get_engine] = get_test_engine
app.dependency_overrides[get_session] = get_test_session


@pytest.fixture(scope="session", autouse=True)
def _seed_recipes():
    with Session(test_engine) as session:
        seed_recipes(session)
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
