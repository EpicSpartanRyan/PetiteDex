from collections.abc import Sequence
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlmodel import Session, col, select

from core.i18n import resolve_lang, strings
from core.recipes import (
    NeighborView,
    RecipeView,
    SlotView,
    decode_tags,
    facet_counts,
    filter_recipes,
    slugify,
    sort_recipes,
)
from dependencies.database import SessionDep
from models.recipe import IngredientPool, Recipe, RecipeNeighbor, RecipeSlot
from routes.pages import FRONTEND

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")

LEVEL_VALUES = {str(n) for n in range(1, 10)} | {"free"}
SORT_VALUES = {"catalog", "name", "energy", "level"}


def _views(session: Session, recipes: Sequence[Recipe]) -> list[RecipeView]:
    """Shell gather: rows become RecipeViews; the core decides the rest."""
    ids = [r.id for r in recipes]
    slots = (
        session.exec(
            select(RecipeSlot).where(col(RecipeSlot.recipe_id).in_(ids))
        ).all()
        if ids
        else []
    )
    neighbors = (
        session.exec(
            select(RecipeNeighbor).where(col(RecipeNeighbor.recipe_id).in_(ids))
        ).all()
        if ids
        else []
    )
    pool_sizes = dict(
        session.exec(
            select(
                IngredientPool.pool,
                func.count(col(IngredientPool.ingredient_id)),
            ).group_by(col(IngredientPool.pool))
        ).all()
    )
    by_slots: dict[int, list[RecipeSlot]] = {}
    for s in slots:
        by_slots.setdefault(s.recipe_id, []).append(s)
    by_neighbors: dict[int, list[RecipeNeighbor]] = {}
    for n in neighbors:
        by_neighbors.setdefault(n.recipe_id, []).append(n)
    views = []
    for r in recipes:
        views.append(
            RecipeView(
                id=r.id,
                slug=r.slug,
                name=r.name,
                quality=r.quality,
                category=r.category,
                method=r.method,
                method_slug=slugify(r.method),
                level=r.level,
                energy=r.energy,
                price=r.price,
                learn_mastery=r.learn_mastery,
                craft_mastery=r.craft_mastery,
                description=r.description,
                unlock=r.unlock,
                effect=r.effect,
                effect_family=r.effect_family,
                effect_tier=r.effect_tier,
                effect_uses=r.effect_uses,
                effect_seconds=r.effect_seconds,
                gift_affinity=r.gift_affinity,
                tags=decode_tags(r.tags_json),
                slots=[
                    SlotView(
                        name=s.name, pool=s.pool, pool_size=pool_sizes.get(s.pool, 0)
                    )
                    for s in by_slots.get(r.id, [])
                ],
                neighbors=[
                    NeighborView(name=n.name, reaction=n.reaction, reason=n.reason)
                    for n in by_neighbors.get(r.id, [])
                ],
            )
        )
    return views


@router.get("/recipes", response_class=HTMLResponse)
async def list_recipes(
    request: Request,
    session: SessionDep,
    q: str | None = None,
    quality: str | None = None,
    category: str | None = None,
    method: str | None = None,
    effect: str | None = None,
    level: str | None = None,
    sort: str | None = None,
):
    level = level if level in LEVEL_VALUES else None
    sort = sort if sort in SORT_VALUES else "catalog"
    recipes = session.exec(select(Recipe).order_by(col(Recipe.id))).all()
    views = _views(session, recipes)
    shown = sort_recipes(
        filter_recipes(
            views,
            quality=quality or None,
            category=category or None,
            method=method or None,
            query=q or None,
            effect_family=effect or None,
            level=level,
        ),
        sort,
    )
    lang = resolve_lang(request.cookies.get("petitedex-lang"))
    return templates.TemplateResponse(
        request,
        "recipes.html",
        {
            "recipes": shown,
            "total": len(views),
            "facets": facet_counts(views),
            "q": q or "",
            "quality": quality or "",
            "category": category or "",
            "method": method or "",
            "effect": effect or "",
            "level": level or "",
            "sort": sort,
            "more_open": bool(level or sort != "catalog"),
            "frontend": FRONTEND,
            "t": strings(lang),
            "lang": lang,
        },
    )


@router.get("/recipes/{slug}", response_class=HTMLResponse)
async def recipe_detail(request: Request, session: SessionDep, slug: str):
    recipe = session.exec(select(Recipe).where(Recipe.slug == slug)).first()
    lang = resolve_lang(request.cookies.get("petitedex-lang"))
    if recipe is None:
        return templates.TemplateResponse(
            request,
            "recipe_404.html",
            {"slug": slug, "frontend": FRONTEND, "t": strings(lang), "lang": lang},
            status_code=404,
        )
    view = _views(session, [recipe])[0]
    return templates.TemplateResponse(
        request,
        "recipe_detail.html",
        {"recipe": view, "frontend": FRONTEND, "t": strings(lang), "lang": lang},
    )
