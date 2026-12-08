from sqlmodel import Field, SQLModel


class Recipe(SQLModel, table=True):
    __tablename__ = "recipes"

    id: int = Field(primary_key=True)
    slug: str = Field(unique=True, index=True)
    name: str
    quality: str
    category: str
    method: str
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
    tags_json: str | None = None


class RecipeSlot(SQLModel, table=True):
    __tablename__ = "recipe_slots"

    id: int | None = Field(default=None, primary_key=True)
    recipe_id: int = Field(foreign_key="recipes.id")
    name: str
    pool: int


class Ingredient(SQLModel, table=True):
    __tablename__ = "ingredients"

    id: int = Field(primary_key=True)
    name: str
    price: int
    quality: str | None = None


class IngredientPool(SQLModel, table=True):
    __tablename__ = "ingredient_pools"

    pool: int = Field(primary_key=True)
    ingredient_id: int = Field(primary_key=True, foreign_key="ingredients.id")


class RecipeNeighbor(SQLModel, table=True):
    __tablename__ = "recipe_neighbors"

    id: int | None = Field(default=None, primary_key=True)
    recipe_id: int = Field(foreign_key="recipes.id")
    name: str
    reaction: str
    reason: str | None = None
