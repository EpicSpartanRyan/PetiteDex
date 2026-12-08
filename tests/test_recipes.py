from conftest import test_engine
from sqlalchemy import func
from sqlmodel import Session, select

from core.i18n import resolve_lang, strings
from core.recipes import RecipeView, filter_recipes, normalize_level, slugify
from models.recipe import Ingredient, IngredientPool, Recipe, RecipeNeighbor, RecipeSlot


def test_seed_counts():
    with Session(test_engine) as session:
        assert session.exec(select(func.count()).select_from(Recipe)).one() == 153
        assert (
            session.exec(select(func.count()).select_from(Ingredient)).one() == 463
        )
        assert (
            session.exec(
                select(func.count(func.distinct(IngredientPool.pool))).select_from(
                    IngredientPool
                )
            ).one()
            == 107
        )
        assert (
            session.exec(select(func.count()).select_from(RecipeSlot)).one() == 421
        )
        assert (
            session.exec(select(func.count()).select_from(RecipeNeighbor)).one()
            == 151
        )


def test_list_renders(client):
    response = client.get("/recipes")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Grain Porridge" in response.text
    assert "153 de 153 recetas" in response.text


def test_filter_by_quality(client):
    with Session(test_engine) as session:
        rare = session.exec(select(Recipe).where(Recipe.quality == "Rare")).first()
    response = client.get("/recipes?quality=Rare")
    assert response.status_code == 200
    assert "30 de 153 recetas" in response.text
    assert rare is not None
    assert rare.name in response.text


def test_filter_by_effect(client):
    with Session(test_engine) as session:
        rows = session.exec(
            select(Recipe).where(Recipe.effect_family == "Mighty Strike")
        ).all()
    response = client.get("/recipes?effect=Mighty+Strike")
    assert response.status_code == 200
    assert f"{len(rows)} de 153 recetas" in response.text
    assert rows[0].name in response.text


def test_search(client):
    response = client.get("/recipes?q=porridge")
    assert response.status_code == 200
    assert "Grain Porridge" in response.text


def test_detail_renders(client):
    response = client.get("/recipes/grain-porridge")
    assert response.status_code == 200
    assert "Grain Porridge" in response.text
    assert "Mighty Strike I" in response.text
    assert "Rebella" in response.text
    assert "Grain" in response.text


def test_detail_not_found(client):
    response = client.get("/recipes/no-existe")
    assert response.status_code == 404
    assert "Receta no encontrada" in response.text
    assert "no-existe" in response.text


def test_slugify():
    assert slugify("Forager's Salad") == "foragers-salad"
    assert slugify("Orchard Party No.\xa01") == "orchard-party-no-1"
    assert slugify("Blissful Floral & Fruit Tea") == "blissful-floral-fruit-tea"


def test_normalize_level():
    assert normalize_level(2) == "2"
    assert normalize_level("Free cooking") == "Free cooking"
    assert normalize_level(None) is None


def test_filter_recipes_pure():
    a = RecipeView(
        id=1,
        slug="a",
        name="Apple Pie",
        quality="Common",
        category="Simple",
        method="Oven",
        method_slug="oven",
        energy=10,
        price=5,
        learn_mastery=1,
        craft_mastery=2,
        description="sweet",
    )
    b = RecipeView(
        id=2,
        slug="b",
        name="Beef Stew",
        quality="Rare",
        category="Banquet",
        method="Cooking Pot",
        method_slug="cooking-pot",
        energy=20,
        price=9,
        learn_mastery=1,
        craft_mastery=2,
        description="hearty",
    )
    assert filter_recipes([a, b], quality="Rare") == [b]
    assert filter_recipes([a, b], query="pie") == [a]
    assert filter_recipes([a, b]) == [a, b]


def test_method_images_served(client):
    for name in ("cooking-pot", "oven", "blender"):
        response = client.get(f"/static/img/method-{name}.webp")
        assert response.status_code == 200
        assert "image/webp" in response.headers["content-type"]


def test_dish_images_served(client):
    for slug in (
        "aromatic-fruit-tea",
        "baa-rilliant-cake",
        "baked-rice-pudding",
        "bamboo-apple-slushie",
        "bbq-meatshrooms",
        "berry-bloom-milk",
        "blissful-floral-fruit-tea",
        "blueberry-peach-bun",
        "blueberry-souffle",
        "campfire-grilled-fish",
        "catch-of-the-day-soup",
        "mushroom-soup",
    ):
        response = client.get(f"/static/img/dish-{slug}.webp")
        assert response.status_code == 200
        assert "image/webp" in response.headers["content-type"]


def test_nav_lottie_icons_served(client):
    for name in ("home", "recipes", "flowers", "neighbors", "furniture", "starsea", "outfits"):
        response = client.get(f"/static/lottie/{name}.json")
        assert response.status_code == 200
        assert "application/json" in response.headers["content-type"]
        assert response.json()["v"] == "5.7.4"


def test_list_has_nav_lottie_icons(client):
    response = client.get("/recipes")
    for name in ("home", "recipes", "flowers", "neighbors", "furniture", "starsea", "outfits"):
        assert f'data-lottie="{name}"' in response.text
    assert "lottie.loadAnimation" in response.text


def test_nav_icon_css_not_squeezed(client):
    """The nav row rule must not match the nested icon spans.

    `.nav span` gave `.nav-icon` 12px of side padding, which under
    border-box squeezed its 24px content box to 0px wide, so the
    lottie SVG rendered at 0x6px and was invisible.
    """
    for path in ("/recipes", "/recipes/aromatic-fruit-tea"):
        response = client.get(path)
        assert response.status_code == 200
        assert ".nav a, .nav > li > span" in response.text
        assert ".nav a, .nav span {" not in response.text
        assert ".nav > li > span { color:" in response.text
        assert ".nav-icon { width: 24px; height: 24px; flex: none; padding: 0; }" in response.text


def test_filter_rows_collapse(client):
    """Filter rows collapse to the active / non-default control only,
    with a 200ms transition like the Discord theme's member list."""
    response = client.get("/recipes")
    assert response.status_code == 200
    assert ".chips:not(:hover):not(:focus-within) .chip:not(.active)" in response.text
    assert ".segments:not(:hover):not(:focus-within)" in response.text
    assert ".filters-panel:not(:hover):not(:focus-within) select.is-default" in response.text
    assert "transition: max-width 0.2s ease, opacity 0.2s ease, padding 0.2s ease, border-width 0.2s ease;" in response.text
    assert ".chips:not(:hover):not(:focus-within) { gap: 0; }" in response.text
    assert ".chip:not(.active) { display: none; }" not in response.text
    # All three selects are at their default value: all carry is-default.
    assert response.text.count('class="is-default"') == 3
    # The Filtrar submit button stays visible as the hover target.
    assert 'type="submit"' in response.text

    response = client.get("/recipes?quality=Rare")
    assert response.status_code == 200
    # Only the two selects still at default carry is-default.
    assert response.text.count('class="is-default"') == 2
    assert '<select name="quality"' in response.text


def test_more_filters_button_toggles_panel(client):
    """'Más filtros' opens the extra panel (level, sort, Reset), like the original.

    The main filters row stays visible; the button toggles the second
    panel only. The panel renders open when a level or a non-default
    sort is active.
    """
    response = client.get("/recipes")
    assert response.status_code == 200
    assert ".more-filters-panel[hidden] { display: none; }" in response.text
    assert 'id="more-filters-panel" hidden' in response.text
    assert 'id="more-filters" aria-expanded="false"' in response.text
    assert 'aria-controls="more-filters-panel"' in response.text
    assert 'data-more="Más filtros" data-less="Menos filtros"' in response.text
    assert 'name="level"' in response.text
    assert 'Nv. 3 (12)' in response.text
    assert 'Free cooking (9)' in response.text
    assert 'name="sort"' in response.text
    assert 'id="reset-more-filters"' in response.text
    # The main filters row is visible, not hidden behind the button.
    assert 'class="filters-panel"' in response.text
    assert 'id="filters-panel" hidden' not in response.text

    response = client.get("/recipes?level=3&sort=name")
    assert response.status_code == 200
    assert 'id="more-filters-panel" hidden' not in response.text
    assert 'id="more-filters" aria-expanded="true"' in response.text

    client.cookies.set("petitedex-lang", "en")
    try:
        response = client.get("/recipes")
        assert response.status_code == 200
        assert 'data-more="More filters" data-less="Fewer filters"' in response.text
    finally:
        client.cookies.clear()


def test_level_filter(client):
    response = client.get("/recipes?level=3")
    assert response.status_code == 200
    assert "12 de 153 recetas" in response.text
    response = client.get("/recipes?level=free")
    assert response.status_code == 200
    assert "9 de 153 recetas" in response.text


def test_sort_orders(client):
    response = client.get("/recipes")
    assert response.status_code == 200
    # Catalog order is the seed order: Blissful Floral & Fruit Tea first.
    assert response.text.index("Blissful Floral &amp; Fruit Tea") < response.text.index("Aromatic Fruit Tea")
    response = client.get("/recipes?sort=name")
    assert response.status_code == 200
    assert response.text.index("Aromatic Fruit Tea") < response.text.index("Wheat Cake")
    response = client.get("/recipes?sort=energy")
    assert response.status_code == 200
    assert response.text.index("Dreamy Chili-Garlic Crab Pot") < response.text.index("Aromatic Fruit Tea")
    response = client.get("/recipes?sort=level")
    assert response.status_code == 200
    first_meta = response.text.split('class="card-meta"', 1)[1][:60]
    assert "Nv. 1" in first_meta
    last_meta = response.text.rsplit('class="card-meta"', 1)[1][:60]
    assert "Nv." not in last_meta


def test_reset_more_filters_resets_only_its_panel(client):
    """Reset clears only level and sort, keeping the other filters."""
    response = client.get("/recipes")
    assert response.status_code == 200
    assert 'id="reset-more-filters"' in response.text
    assert 'levelSelect.value = "";' in response.text
    assert 'sortSelect.value = "catalog";' in response.text
    assert 'recipesForm.action = "/recipes#more-filters";' in response.text


def test_reset_target_keeps_other_filters(client):
    """The URL Reset submits to keeps quality, drops level/sort."""
    import re

    def count(response):
        match = re.search(r"(\d+) de 153 recetas", response.text)
        assert match is not None
        return int(match.group(1))

    before = client.get("/recipes?quality=Rare&level=3&sort=name")
    after = client.get("/recipes?quality=Rare")
    assert count(after) > count(before)
    assert 'id="more-filters-panel" hidden' in after.text


def test_filter_selects_apply_on_change(client):
    """Choosing a filter applies it at once, no Filtrar click needed."""
    response = client.get("/recipes")
    assert response.status_code == 200
    assert 'document.addEventListener("change", function (event) {' in response.text
    assert 'if (target && target.tagName === "SELECT" && target.form === recipesForm) { recipesForm.submit(); }' in response.text


def test_list_shows_dish_images(client):
    response = client.get("/recipes")
    assert "/static/img/method-cooking-pot.webp" in response.text
    assert "/static/img/dish-blissful-floral-fruit-tea.webp" in response.text
    assert 'class="dish"' in response.text
    assert "onerror" in response.text


def test_dish_images_not_circularly_cropped(client):
    """Dish images show the whole illustration, not a circular crop.

    The `.dish` frame was a square with a 50% radius and object-fit
    cover, which cut the corners and sides of the artwork. The 56px
    list-view thumb stays a circular cover thumbnail on purpose.
    """
    import re

    for path in ("/recipes", "/recipes/dreamy-fish-trio"):
        response = client.get(path)
        assert response.status_code == 200
        rule = re.search(r"\.dish \{[^}]*\}", response.text)
        assert rule is not None
        assert "50%" not in rule.group(0)
        assert "object-fit: cover" not in rule.group(0)
        assert "height: auto" in rule.group(0)
    response = client.get("/recipes")
    assert ".grid.list .dish { width: 56px; height: 56px; margin: 0; flex: none; object-fit: cover; border-radius: 50%; }" in response.text


def test_language_english(client):
    client.cookies.set("petitedex-lang", "en")
    try:
        response = client.get("/recipes")
        assert response.status_code == 200
        assert "Recipe Book" in response.text
        assert "153 of 153 recipes" in response.text
        assert "Search dishes or ingredients" in response.text
    finally:
        client.cookies.clear()


def test_language_english_detail(client):
    client.cookies.set("petitedex-lang", "en")
    try:
        response = client.get("/recipes/grain-porridge")
        assert response.status_code == 200
        assert "Details" in response.text
        assert "Ingredients" in response.text
    finally:
        client.cookies.clear()


def test_resolve_lang():
    assert resolve_lang("en") == "en"
    assert resolve_lang("EN") == "en"
    assert resolve_lang(None) == "es"
    assert resolve_lang("fr") == "es"
    assert strings("en")["title"] == "Recipe Book"
    assert strings("es")["title"] == "Recetario"
