from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from dependencies.database import init_db, session_context
from routes.pages import router as pages_router
from routes.recipes import router as recipes_router
from routes.users import router as users_router
from routes.users_pages import router as users_pages_router
from services.seed_recipes import seed_recipes


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with session_context() as session:
        seed_recipes(session)
    yield

app = FastAPI(lifespan=lifespan)
app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).resolve().parent / "static"),
    name="static",
)
app.include_router(pages_router)
app.include_router(recipes_router)
app.include_router(users_router)
app.include_router(users_pages_router)

