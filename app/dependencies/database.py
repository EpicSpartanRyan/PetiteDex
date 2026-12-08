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

@contextmanager
def session_context():
    with Session(get_engine()) as session:
        yield session

def get_session():
    with session_context() as session:
        yield session

# For FastAPI routes, we can use Depends to inject the session.
SessionDep = Annotated[Session, Depends(get_session)]
