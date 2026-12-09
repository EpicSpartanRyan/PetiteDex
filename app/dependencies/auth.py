"""FastAPI dependencies for auth: the seams tests inject through.

Every dependency receives the already-assembled graph from `app.state`
(the composition root built it at startup) and hands a piece of it down.
A test overrides `get_providers` or `get_token_service` with
`app.dependency_overrides` and the routes run against the fakes through
exactly the same mechanism as production.

The aliases follow the repo's `SessionDep` pattern: the seam has a name,
and no route calls `Depends(...)` in a default.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from core.auth import (
    SESSION_COOKIE,
    OAuthProvider,
    TokenService,
)
from dependencies.database import SessionDep
from models.user import User
from services.auth_graph import AuthGraph


def get_auth_graph(request: Request) -> AuthGraph:
    graph = getattr(request.app.state, "auth_graph", None)
    if graph is None:
        raise HTTPException(status_code=503, detail="Auth no configurada")
    return graph


AuthGraphDep = Annotated[AuthGraph, Depends(get_auth_graph)]


def get_token_service(graph: AuthGraphDep) -> TokenService:
    if graph.token_service is None:
        raise HTTPException(
            status_code=503,
            detail="Auth no configurada: falta PETITEDEX_JWT_SECRET",
        )
    return graph.token_service


TokenServiceDep = Annotated[TokenService, Depends(get_token_service)]


def get_providers(graph: AuthGraphDep) -> dict[str, OAuthProvider]:
    return graph.providers


ProvidersDep = Annotated[dict[str, OAuthProvider], Depends(get_providers)]


def get_current_user(
    request: Request,
    session: SessionDep,
    token_service: TokenServiceDep,
) -> User:
    """The bearer check: cookie first, Authorization header second. A
    missing, expired or tampered token is a 401, never a redirect."""
    token = request.cookies.get(SESSION_COOKIE)
    if token is None:
        header = request.headers.get("Authorization", "")
        if header.lower().startswith("bearer "):
            token = header[7:].strip() or None
    if token is None:
        raise HTTPException(status_code=401, detail="Falta el token de acceso")
    claims = token_service.verify(token, datetime.now(UTC))
    if claims is None:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
    try:
        user_id = int(claims.sub)
    except ValueError:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
