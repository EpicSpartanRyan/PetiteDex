"""Composition root for authentication: the one place where the auth object
graph is assembled (Seemann, 2011). Everything below it just receives.

The root reads the environment once, builds the token service and the
provider clients from that config, and hands the finished graph down. No
handler, service or route reads the environment or builds a client.

If PETITEDEX_JWT_SECRET is not set, auth stays off instead of breaking the
app: the graph carries no token service and no providers, the auth routes
answer 503/404, and the rest of the app (recipes, users demo) works as
before. Set the secret and the provider credentials to switch auth on.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass

from core.auth import OAuthProvider, TokenService
from services.oauth_providers import (
    FACEBOOK_GRAPH_VERSION_DEFAULT,
    AuthlibOAuthProvider,
    ProviderConfig,
    facebook_config,
    google_config,
)
from services.tokens import JoseTokenService

ENV_JWT_SECRET = "PETITEDEX_JWT_SECRET"
ENV_JWT_EXPIRY_MINUTES = "PETITEDEX_JWT_EXPIRY_MINUTES"
ENV_COOKIE_SECURE = "PETITEDEX_COOKIE_SECURE"
ENV_GOOGLE_CLIENT_ID = "GOOGLE_CLIENT_ID"
ENV_GOOGLE_CLIENT_SECRET = "GOOGLE_CLIENT_SECRET"
ENV_FACEBOOK_CLIENT_ID = "FACEBOOK_CLIENT_ID"
ENV_FACEBOOK_CLIENT_SECRET = "FACEBOOK_CLIENT_SECRET"
ENV_FACEBOOK_GRAPH_VERSION = "FACEBOOK_GRAPH_VERSION"


@dataclass(frozen=True)
class AuthSettings:
    """Parsed auth configuration. `from_env` is the only place that reads
    the environment; everything else receives this value."""

    jwt_secret: str | None
    jwt_expiry_minutes: int = 60
    cookie_secure: bool = False
    google_client_id: str | None = None
    google_client_secret: str | None = None
    facebook_client_id: str | None = None
    facebook_client_secret: str | None = None
    facebook_graph_version: str = FACEBOOK_GRAPH_VERSION_DEFAULT

    @staticmethod
    def from_env(env: Mapping[str, str] = os.environ) -> "AuthSettings":
        secret = env.get(ENV_JWT_SECRET) or None
        try:
            expiry = int(env.get(ENV_JWT_EXPIRY_MINUTES, "60"))
        except ValueError:
            expiry = 60
        return AuthSettings(
            jwt_secret=secret,
            jwt_expiry_minutes=expiry if expiry > 0 else 60,
            cookie_secure=env.get(ENV_COOKIE_SECURE, "false").lower() == "true",
            google_client_id=env.get(ENV_GOOGLE_CLIENT_ID) or None,
            google_client_secret=env.get(ENV_GOOGLE_CLIENT_SECRET) or None,
            facebook_client_id=env.get(ENV_FACEBOOK_CLIENT_ID) or None,
            facebook_client_secret=env.get(ENV_FACEBOOK_CLIENT_SECRET) or None,
            facebook_graph_version=env.get(
                ENV_FACEBOOK_GRAPH_VERSION, FACEBOOK_GRAPH_VERSION_DEFAULT
            ),
        )


@dataclass
class AuthGraph:
    """The assembled auth graph. `token_service` is None while auth is
    off (no JWT secret configured); `providers` only holds the providers
    whose credentials are configured."""

    token_service: TokenService | None
    providers: dict[str, OAuthProvider]
    cookie_secure: bool
    jwt_expiry_minutes: int


def _provider_configs(settings: AuthSettings) -> list[ProviderConfig]:
    """The registry, as data: a provider is wired here, with its
    credentials from settings, and nowhere else."""
    configs: list[ProviderConfig] = []
    if settings.google_client_id and settings.google_client_secret:
        configs.append(
            google_config(
                settings.google_client_id, settings.google_client_secret
            )
        )
    if settings.facebook_client_id and settings.facebook_client_secret:
        configs.append(
            facebook_config(
                settings.facebook_client_id,
                settings.facebook_client_secret,
                settings.facebook_graph_version,
            )
        )
    return configs


def build_auth_graph(settings: AuthSettings) -> AuthGraph:
    """Assemble the graph from parsed settings. Called once, at startup,
    from main.py — the visible composition root."""
    token_service: TokenService | None = None
    if settings.jwt_secret is not None:
        token_service = JoseTokenService(
            settings.jwt_secret, expiry_minutes=settings.jwt_expiry_minutes
        )
    providers: dict[str, OAuthProvider] = {
        config.name: AuthlibOAuthProvider(config)
        for config in _provider_configs(settings)
    }
    return AuthGraph(
        token_service=token_service,
        providers=providers,
        cookie_secure=settings.cookie_secure,
        jwt_expiry_minutes=settings.jwt_expiry_minutes,
    )
