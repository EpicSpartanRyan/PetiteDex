"""Pure core for Recipes: parsing and decisions, no I/O.

The shell gathers (files, HTTP, SQLite); the core only ever sees valid
values. The seed file is parsed at the boundary into SeedData; every
decision after that works on plain values.
"""

import json
import re

from pydantic import BaseModel, Field

# --- Parse boundary: the seed file's shape. ---


class SeedSlot(BaseModel):
    name: str
    pool: int


class SeedNeighbor(BaseModel):
    name: str
    reaction: str
    reason: str | None = None


class SeedIngredient(BaseModel):
    id: str
    name: str
    price: int
    quality: str | None = None


class SeedPool(BaseModel):
    pool: int
    ingredientIds: list[str]


class SeedRecipe(BaseModel):
    id: str
    name: str
    slug: str
    quality: str
    category: str
    method: str
    level: int | str | None = None
    energy: int
    price: int
    learnMastery: int
    craftMastery: int
    description: str
    unlock: str | None = None
    effect: str | None = None
    effectFamily: str | None = None
    effectTier: str | None = None
    effectUses: int | None = None
    effectSeconds: int | None = None
    giftAffinity: int | None = None
    tags: list[str] = Field(default_factory=list)
    slots: list[SeedSlot] = Field(default_factory=list)
    neighbors: list[SeedNeighbor] = Field(default_factory=list)


class SeedData(BaseModel):
    recipes: list[SeedRecipe]
    ingredients: list[SeedIngredient]
    pools: list[SeedPool]


# --- Pure helpers. ---


def slugify(name: str) -> str:
    """Lowercase, drop & and apostrophes, anything else non-alphanumeric
    becomes one hyphen, no leading or trailing hyphen."""
    slug = name.lower().replace("&", "").replace("'", "")
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


def normalize_level(value: int | str | None) -> str | None:
    """Levels are 1-9, the string "Free cooking", or missing (Secret)."""
    if value is None:
        return None
    return str(value)


def encode_tags(tags: list[str]) -> str | None:
    return json.dumps(tags, ensure_ascii=False) if tags else None


def decode_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    parsed = json.loads(raw)
    return [str(t) for t in parsed] if isinstance(parsed, list) else []


def seed_to_rows(seed: SeedData) -> dict[str, list[dict]]:
    """Validated seed in, plain row dicts out. No I/O, no database."""
    recipes: list[dict] = []
    slots: list[dict] = []
    neighbors: list[dict] = []
    for r in seed.recipes:
        recipes.append(
            {
                "id": int(r.id),
                "slug": r.slug,
                "name": r.name,
                "quality": r.quality,
                "category": r.category,
                "method": r.method,
                "level": normalize_level(r.level),
                "energy": r.energy,
                "price": r.price,
                "learn_mastery": r.learnMastery,
                "craft_mastery": r.craftMastery,
                "description": r.description,
                "unlock": r.unlock,
                "effect": r.effect,
                "effect_family": r.effectFamily,
                "effect_tier": r.effectTier,
                "effect_uses": r.effectUses,
                "effect_seconds": r.effectSeconds,
                "gift_affinity": r.giftAffinity,
                "tags_json": encode_tags(r.tags),
            }
        )
        for s in r.slots:
            slots.append({"recipe_id": int(r.id), "name": s.name, "pool": s.pool})
        for n in r.neighbors:
            neighbors.append(
                {
                    "recipe_id": int(r.id),
                    "name": n.name,
                    "reaction": n.reaction,
                    "reason": n.reason,
                }
            )
    ingredients = [
        {"id": int(i.id), "name": i.name, "price": i.price, "quality": i.quality}
        for i in seed.ingredients
    ]
    pools = [
        {"pool": p.pool, "ingredient_id": int(iid)}
        for p in seed.pools
        for iid in p.ingredientIds
    ]
    return {
        "recipes": recipes,
        "slots": slots,
        "neighbors": neighbors,
        "ingredients": ingredients,
        "pools": pools,
    }


# --- Views: what the pages render. ---


class SlotView(BaseModel):
    name: str
    pool: int
    pool_size: int


class NeighborView(BaseModel):
    name: str
    reaction: str
    reason: str | None = None


class RecipeView(BaseModel):
    id: int
    slug: str
    name: str
    quality: str
    category: str
    method: str
    method_slug: str
    level: str | None = None
    energy: int
    price: int
    learn_mastery: int
    craft_mastery: int
    description: str
    unlock: str | None = None
    effect: str | None = None
    effect_family: str | None = None
    effect_tier: str | None = None
    effect_uses: int | None = None
    effect_seconds: int | None = None
    gift_affinity: int | None = None
    tags: list[str] = Field(default_factory=list)
    slots: list[SlotView] = Field(default_factory=list)
    neighbors: list[NeighborView] = Field(default_factory=list)


def filter_recipes(
    recipes: list[RecipeView],
    *,
    quality: str | None = None,
    category: str | None = None,
    method: str | None = None,
    query: str | None = None,
    effect_family: str | None = None,
    level: str | None = None,
) -> list[RecipeView]:
    """Pure list filter. Empty filters match everything.

    `level` is "1"-"9" or "free" (the "Free cooking" recipes).
    """
    q = (query or "").strip().lower()
    out = []
    for r in recipes:
        if quality and r.quality != quality:
            continue
        if category and r.category != category:
            continue
        if method and r.method != method:
            continue
        if effect_family and r.effect_family != effect_family:
            continue
        if level:
            want = "Free cooking" if level == "free" else level
            if r.level != want:
                continue
        if q and q not in r.name.lower() and q not in r.description.lower():
            continue
        out.append(r)
    return out


def _level_rank(level: str | None) -> tuple[int, int]:
    """Sort rank for "Lowest level": 1-9 first, then Free cooking, then missing."""
    if level is None:
        return (2, 0)
    if level == "Free cooking":
        return (1, 0)
    try:
        return (0, int(level))
    except ValueError:
        return (2, 0)


def sort_recipes(recipes: list[RecipeView], sort: str = "catalog") -> list[RecipeView]:
    """Pure list sort. `catalog` is the seed order (recipe id)."""
    if sort == "name":
        return sorted(recipes, key=lambda r: (r.name.lower(), r.id))
    if sort == "energy":
        return sorted(recipes, key=lambda r: (-r.energy, r.id))
    if sort == "level":
        return sorted(recipes, key=lambda r: (*_level_rank(r.level), r.id))
    return sorted(recipes, key=lambda r: r.id)


def facet_counts(recipes: list[RecipeView]) -> dict[str, dict[str, int]]:
    """How many recipes each filter value matches, for the filter form."""
    counts: dict[str, dict[str, int]] = {
        "quality": {},
        "category": {},
        "method": {},
        "effect_family": {},
        "level": {},
    }
    for r in recipes:
        for key, val in (
            ("quality", r.quality),
            ("category", r.category),
            ("method", r.method),
            ("effect_family", r.effect_family),
            ("level", "free" if r.level == "Free cooking" else r.level),
        ):
            if val is None:
                continue
            counts[key][val] = counts[key].get(val, 0) + 1
    return counts
