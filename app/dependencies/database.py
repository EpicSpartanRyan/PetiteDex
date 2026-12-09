"""Shell: the database engine and the per-request session seam.

Two wirings, one seam (`SessionDep`):

- Server (lifespan on): `get_engine` is a lifespan dependency — one
  engine, created at startup, shared across requests, disposed at
  shutdown. `startup` creates the tables and seeds the recipes once,
  also at startup. `create_app` in `main.py` registers both.
- Vercel (Mangum, lifespan="off"): the lifespan protocol never runs,
  so lifespan dependencies never resolve — a request that needed one
  fails with FastAPI's `DependencyScopeError` (verified 2026-12-09
  against FastAPI 0.166.0 with `uvicorn --lifespan off`). The Vercel
  app therefore registers no lifespan dependency
  (`create_app(lifespan_off=True)`); the engine is created lazily on
  first use and the tables + seed run then too.

The engine lives in one module-level holder, shared by both wirings:
the lifespan dependency fills it at startup, the lazy path fills it
on first use. `get_session` never knows which wiring ran.
"""

import os
import threading
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

# Se importan por su efecto: registran los modelos en SQLModel.metadata para create_all().
from models.recipe import (  # noqa: F401
    Ingredient,
    IngredientPool,
    Recipe,
    RecipeNeighbor,
    RecipeSlot,
)
from models.user import User  # noqa: F401
from services.seed_recipes import seed_recipes

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fastvercel.db")

_engine: Engine | None = None
_init_lock = threading.Lock()


def _create_engine() -> Engine:
    connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
    return create_engine(DATABASE_URL, connect_args=connect_args)


def get_engine():
    """Lifespan dependency: one engine for the whole app lifetime.

    Created once at startup, shared across requests, disposed at
    shutdown.
    """
    global _engine
    engine = _create_engine()
    _engine = engine
    try:
        yield engine
    finally:
        engine.dispose()
        _engine = None


EngineDep = Annotated[Engine, Depends(get_engine, scope="lifespan")]


def _ensure_user_auth_columns(engine: Engine) -> None:
    """Migration-safe: create_all() never adds columns to an existing table,
    so a dev database created before auth keeps working. Adds the two
    nullable auth columns when they are missing; a no-op otherwise.
    SQLite only: other engines get fresh tables from create_all()."""
    if not str(engine.url).startswith("sqlite"):
        return
    with engine.begin() as conn:
        existing = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)")
        }
        for column in ("provider", "provider_subject"):
            if column not in existing:
                conn.exec_driver_sql(
                    f"ALTER TABLE users ADD COLUMN {column} TEXT"
                )


def _ensure_db_ready(engine: Engine) -> None:
    """Tables + auth columns + seed, once. Idempotent: `create_all` is a
    no-op on existing tables, the column migration checks first, and
    the seed returns early when recipes exist."""
    SQLModel.metadata.create_all(engine)
    _ensure_user_auth_columns(engine)
    with Session(engine) as session:
        seed_recipes(session)


def startup(engine: EngineDep) -> None:
    """Lifespan dependency: tables + seed, once at startup."""
    _ensure_db_ready(engine)


def get_session():
    """Per-request session over the process engine.

    Server path: the engine already exists (the lifespan dependency
    created it) and the tables + seed already ran at startup. Vercel
    path: the engine is created lazily on first use, and the tables +
    seed run then — the double-checked lock keeps concurrent first
    requests from initializing twice.
    """
    global _engine
    engine = _engine
    if engine is None:
        with _init_lock:
            engine = _engine
            if engine is None:
                engine = _create_engine()
                _ensure_db_ready(engine)
                _engine = engine
    with Session(engine) as session:
        yield session


# For FastAPI routes, we can use Depends to inject the session.
SessionDep = Annotated[Session, Depends(get_session)]
