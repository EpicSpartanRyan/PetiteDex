"""Shell: reads the seed file and inserts it, once, in one transaction.

Gather the file, parse it at the boundary (SeedData), let the core turn it
into rows, then commit everything atomically. If the recipes table already
has rows, there is nothing to do.
"""

import json
from pathlib import Path

from sqlmodel import Session, select

from core.recipes import SeedData, seed_to_rows
from models.recipe import Ingredient, IngredientPool, Recipe, RecipeNeighbor, RecipeSlot

SEED_PATH = Path(__file__).resolve().parent.parent / "data" / "recipes_seed.json"


def seed_recipes(session: Session) -> dict[str, int]:
    if session.exec(select(Recipe).limit(1)).first() is not None:
        return {"recipes": 0, "slots": 0, "neighbors": 0, "ingredients": 0, "pools": 0}
    seed = SeedData.model_validate(json.loads(SEED_PATH.read_text(encoding="utf-8")))
    rows = seed_to_rows(seed)
    session.add_all([Recipe(**r) for r in rows["recipes"]])
    session.add_all([Ingredient(**r) for r in rows["ingredients"]])
    session.add_all([RecipeSlot(**r) for r in rows["slots"]])
    session.add_all([RecipeNeighbor(**r) for r in rows["neighbors"]])
    session.add_all([IngredientPool(**r) for r in rows["pools"]])
    session.commit()
    return {k: len(v) for k, v in rows.items()}
