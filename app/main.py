from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

from dependencies.database import startup
from routes.auth import router as auth_router
from routes.pages import router as pages_router
from routes.recipes import router as recipes_router
from routes.users import router as users_router
from routes.users_pages import router as users_pages_router
from services.auth_graph import AuthSettings, build_auth_graph


def create_app(*, lifespan_off: bool = False) -> FastAPI:
    """Composition root: assembles the app.

    Server (lifespan on): the `startup` lifespan dependency creates
    the engine, the tables and the recipe seed once, at startup.
    Vercel (`lifespan_off=True`, Mangum runs with lifespan="off"): no
    lifespan dependency is registered — with lifespan off they never
    resolve and every request would fail with DependencyScopeError
    (verified against FastAPI 0.166.0). The engine is created lazily
    on first use instead; see `dependencies.database`.
    """
    app = FastAPI(
        dependencies=[] if lifespan_off else [Depends(startup, scope="lifespan")]
    )
    # Composition root: the auth graph is assembled once, at import time, from
    # the environment — not in lifespan, because the Vercel entrypoint runs
    # with lifespan="off" and would otherwise never build it. Without
    # PETITEDEX_JWT_SECRET the graph carries no token service and auth stays
    # off; the rest of the app works as before.
    app.state.auth_graph = build_auth_graph(AuthSettings.from_env())
    app.mount(
        "/static",
        StaticFiles(directory=Path(__file__).resolve().parent / "static"),
        name="static",
    )
    app.include_router(pages_router)
    app.include_router(recipes_router)
    app.include_router(users_router)
    app.include_router(users_pages_router)
    app.include_router(auth_router)
    return app


app = create_app()
