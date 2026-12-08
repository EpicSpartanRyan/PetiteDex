import platform
import sqlite3
from importlib import metadata
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")

# Frontend: las librerías, con el CDN, la versión que carga la página y su repo.
FRONTEND = [
    {
        "name": "GSAP",
        "version": "3.15.1",
        "cdn": "https://cdn.jsdelivr.net/npm/gsap@3.15.1/dist/gsap.min.js",
        "note": "La animación de entrada de la página y las tarjetas.",
        "repo": "https://github.com/greensock/GSAP",
    },
    {
        "name": "anime.js",
        "version": "4.5.0",
        "cdn": "https://cdn.jsdelivr.net/npm/animejs@4.5.0/dist/bundles/anime.umd.min.js",
        "note": "Las micro-animaciones de las versiones.",
        "repo": "https://github.com/juliangarnier/anime",
    },
    {
        "name": "Motion",
        "version": "15.0.1",
        "cdn": "https://cdn.jsdelivr.net/npm/motion@15.0.1/dist/motion.js",
        "note": "Las tarjetas se levantan al pasar el puntero.",
        "repo": "https://github.com/motiondivision/motion",
    },
    {
        "name": "Lottie",
        "version": "5.13.0",
        "cdn": "https://cdnjs.cloudflare.com/ajax/libs/lottie-web/5.13.0/lottie.min.js",
        "note": "La animación de éxito de arriba, en SVG.",
        "repo": "https://github.com/airbnb/lottie-web",
    },
    {
        "name": "htmx",
        "version": "2.0.11",
        "cdn": "https://cdn.jsdelivr.net/npm/htmx.org@2.0.11/dist/htmx.min.js",
        "note": "Las páginas interactivas sin recargar: la lista de usuarios.",
        "repo": "https://github.com/bigskysoftware/htmx",
    },
]

LOTTIE_ANIMATION = "https://assets9.lottiefiles.com/packages/lf20_jbrw3hcz.json"


def _pkg_version(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "—"


def backend_stack() -> list[dict[str, str]]:
    return [
        {"name": "FastAPI", "version": _pkg_version("fastapi"), "note": "El framework web y la API.", "repo": "https://github.com/fastapi/fastapi"},
        {"name": "SQLModel", "version": _pkg_version("sqlmodel"), "note": "Los modelos y el acceso a la base de datos.", "repo": "https://github.com/fastapi/sqlmodel"},
        {"name": "Jinja2", "version": _pkg_version("jinja2"), "note": "Las plantillas, como esta página.", "repo": "https://github.com/pallets/jinja"},
        {"name": "Mangum", "version": _pkg_version("mangum"), "note": "El adaptador que corre la app en Vercel.", "repo": "https://github.com/Kludex/mangum"},
        {"name": "Uvicorn", "version": _pkg_version("uvicorn"), "note": "El servidor local de desarrollo.", "repo": "https://github.com/Kludex/uvicorn"},
        {"name": "Python", "version": platform.python_version(), "note": "El lenguaje de todo el backend.", "repo": "https://github.com/python/cpython"},
        {"name": "SQLite", "version": sqlite3.sqlite_version, "note": "La base de datos, un solo archivo.", "repo": "https://github.com/sqlite/sqlite"},
    ]


@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"backend": backend_stack(), "frontend": FRONTEND, "lottie_animation": LOTTIE_ANIMATION},
    )
