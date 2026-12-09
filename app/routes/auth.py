"""Auth routes: the thin shell around the auth core.

GET /auth/login/{provider}    -> redirect to the provider
GET /auth/callback/{provider} -> code exchange, user link, JWT cookie, redirect home
GET /auth/me                  -> the logged-in user, or 401
POST /auth/logout             -> clear the session cookie

The routes gather (request, cookies, query), parse at the boundary (the
provider name, the state round-trip), call the core / the injected ports,
and act (redirect, set cookie). No route builds a client or reads the
environment: the provider and the token service arrive injected.
"""

import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlmodel import SQLModel

from core.auth import (
    OAUTH_STATE_COOKIE,
    SESSION_COOKIE,
    OAuthProvider,
    parse_provider_name,
    verify_oauth_state,
)
from dependencies.auth import CurrentUserDep, ProvidersDep, TokenServiceDep
from dependencies.database import SessionDep
from services.auth_graph import AuthGraph
from services.auth_users import find_or_create_user
from services.oauth_providers import ProviderError

router = APIRouter(prefix="/auth", tags=["auth"])


class AuthUserPublic(SQLModel):
    id: int
    username: str
    email: str
    provider: str | None = None


def _callback_url(request: Request, provider: str) -> str:
    return str(request.url_for("auth_callback", provider=provider))


def _lookup_provider(
    providers: dict[str, OAuthProvider], raw: str
) -> OAuthProvider:
    try:
        name = parse_provider_name(raw, providers.keys())
    except ValueError:
        raise HTTPException(status_code=404, detail="Proveedor no configurado")
    return providers[name]


@router.get("/login/{provider}")
def auth_login(
    provider: str,
    request: Request,
    providers: ProvidersDep,
):
    target = _lookup_provider(providers, provider)
    state = secrets.token_urlsafe(32)
    url = target.authorization_url(
        state=state, redirect_uri=_callback_url(request, provider)
    )
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(
        OAUTH_STATE_COOKIE,
        state,
        httponly=True,
        samesite="lax",
        max_age=600,
        path="/auth",
    )
    return response


@router.get("/callback/{provider}")
def auth_callback(
    provider: str,
    request: Request,
    session: SessionDep,
    providers: ProvidersDep,
    token_service: TokenServiceDep,
):
    target = _lookup_provider(providers, provider)
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    expected_state = request.cookies.get(OAUTH_STATE_COOKIE)
    if not code:
        raise HTTPException(status_code=400, detail="Falta el código del proveedor")
    if not verify_oauth_state(expected_state, state):
        raise HTTPException(status_code=400, detail="Estado OAuth inválido")
    try:
        identity = target.fetch_profile(
            code=code,
            redirect_uri=_callback_url(request, provider),
            state=state or "",
        )
    except ProviderError:
        raise HTTPException(
            status_code=502, detail="El proveedor no respondió"
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    user = find_or_create_user(session, identity)
    session.commit()
    session.refresh(user)
    if user.id is None:
        raise HTTPException(status_code=500, detail="No se pudo crear el usuario")
    token = token_service.issue(user.id, identity, datetime.now(UTC))
    graph: AuthGraph = request.app.state.auth_graph
    response = RedirectResponse("/", status_code=302)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=graph.cookie_secure,
        samesite="lax",
        max_age=graph.jwt_expiry_minutes * 60,
        path="/",
    )
    response.delete_cookie(OAUTH_STATE_COOKIE, path="/auth")
    return response


@router.get("/me", response_model=AuthUserPublic)
def auth_me(current_user: CurrentUserDep):
    return current_user


@router.post("/logout")
def auth_logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
