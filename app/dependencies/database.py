import os
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends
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

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fastvercel.db")
_engine = None

def get_engine():
    global _engine
    if _engine is None:
        connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
        _engine = create_engine(DATABASE_URL, connect_args=connect_args)
    return _engine

def init_db():
    SQLModel.metadata.create_all(get_engine())
    _ensure_user_auth_columns(get_engine())


def _ensure_user_auth_columns(engine):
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

@contextmanager
def session_context():
    with Session(get_engine()) as session:
        yield session

def get_session():
    with session_context() as session:
        yield session

# For FastAPI routes, we can use Depends to inject the session.
SessionDep = Annotated[Session, Depends(get_session)]
