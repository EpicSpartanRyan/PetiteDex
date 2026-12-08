from contextlib import asynccontextmanager

from fastapi import FastAPI

from dependencies.database import init_db
from routes.pages import router as pages_router
from routes.users import router as users_router
from routes.users_pages import router as users_pages_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(pages_router)
app.include_router(users_router)
app.include_router(users_pages_router)

