from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlmodel import select

from dependencies.database import SessionDep
from models.user import User
from routes.pages import FRONTEND, templates

router = APIRouter(prefix="/usuarios", tags=["usuarios"])

HTMX = next(lib for lib in FRONTEND if lib["name"] == "htmx")


def _row(
    request: Request,
    user: User,
    template: str = "_user_row.html",
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request, template, {"user": user}, status_code=status_code
    )


@router.get("", response_class=HTMLResponse)
def users_page(request: Request, session: SessionDep):
    users = session.exec(select(User)).all()
    return templates.TemplateResponse(
        request, "usuarios.html", {"users": users, "htmx": HTMX}
    )


@router.post("", response_class=HTMLResponse, status_code=201)
def create_user_row(
    request: Request,
    session: SessionDep,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
):
    user = User(username=username, email=email, password=password)
    session.add(user)
    session.commit()
    session.refresh(user)
    return _row(request, user, status_code=201)


@router.get("/{user_id}/fila", response_class=HTMLResponse)
def user_row(request: Request, user_id: int, session: SessionDep):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return _row(request, user)


@router.get("/{user_id}/editar", response_class=HTMLResponse)
def edit_user_row(request: Request, user_id: int, session: SessionDep):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return _row(request, user, "_user_row_edit.html")


@router.patch("/{user_id}", response_class=HTMLResponse)
def update_user_row(
    request: Request,
    user_id: int,
    session: SessionDep,
    username: str = Form(...),
    email: str = Form(...),
):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    user.username = username
    user.email = email
    session.add(user)
    session.commit()
    session.refresh(user)
    return _row(request, user)


@router.delete("/{user_id}", response_class=HTMLResponse)
def delete_user_row(user_id: int, session: SessionDep):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    session.delete(user)
    session.commit()
    return HTMLResponse(content="")
