"""Pure core for authentication: claims, provider identity, expiry math.

Everything here is values in, values out. No I/O, no clock, no secrets, no
network: the shell supplies the time, the secret and the provider responses,
and the core only decides what they mean. See the FCIS skill:
dependencies come in as arguments, parse at the boundary, and the core
never sees a raw dict.
"""

import hmac
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

# Access tokens live 60 minutes. No refresh-token rotation in v1: when the
# token expires the user logs in again through the provider.
ACCESS_TOKEN_TTL_MINUTES = 60

# Cookie names. The session cookie is the primary token transport; the
# Authorization: Bearer header is the API fallback.
SESSION_COOKIE = "petitedex_session"
OAUTH_STATE_COOKIE = "petitedex_oauth_state"

_USERNAME_CHARS = re.compile(r"[^a-z0-9_]")


@dataclass(frozen=True)
class Claims:
    """The decoded content of an access token. Built by the core, signed by
    the shell; the shell never invents a field the core did not compute."""

    sub: str  # app user id, as a string
    provider: str
    email: str
    name: str
    iat: int  # issued-at, epoch seconds
    exp: int  # expiry, epoch seconds


@dataclass(frozen=True)
class ProviderIdentity:
    """A provider-agnostic user identity: who the provider says this person
    is. The shell persists it; the core only maps the raw profile into it."""

    provider: str
    subject: str  # provider-side stable user id (Google `sub`, Facebook `id`)
    email: str
    name: str


class TokenService(Protocol):
    """Port: issue and verify access tokens. The shell implements it (the
    JWT signing lives in the shell); the core defines what a token means.
    Tests inject a fake through this same port."""

    def issue(
        self, user_id: int, identity: ProviderIdentity, now: datetime
    ) -> str: ...

    def verify(self, token: str, now: datetime) -> Claims | None: ...


class OAuthProvider(Protocol):
    """Port: one social login provider. The shell implements it with an
    Authlib client; tests inject a fake through this same port. The client
    behind the port is built once per call from the provider's config, so
    no token state is ever shared between requests."""

    @property
    def name(self) -> str: ...

    def authorization_url(self, state: str, redirect_uri: str) -> str: ...

    def fetch_profile(self, code: str, redirect_uri: str, state: str) -> ProviderIdentity: ...


def build_claims(
    user_id: int,
    identity: ProviderIdentity,
    issued_at: datetime,
    ttl_minutes: int = ACCESS_TOKEN_TTL_MINUTES,
) -> Claims:
    """Pure: the token payload for a user, with expiry computed from the
    issued-at time the shell passes in."""
    iat = int(issued_at.timestamp())
    exp = int((issued_at + timedelta(minutes=ttl_minutes)).timestamp())
    return Claims(
        sub=str(user_id),
        provider=identity.provider,
        email=identity.email,
        name=identity.name,
        iat=iat,
        exp=exp,
    )


def claims_to_dict(claims: Claims) -> dict[str, object]:
    return {
        "sub": claims.sub,
        "provider": claims.provider,
        "email": claims.email,
        "name": claims.name,
        "iat": claims.iat,
        "exp": claims.exp,
    }


def parse_claims(payload: Mapping[str, object]) -> Claims:
    """Parse at the boundary: the shell hands the decoded JWT payload (a raw
    dict) here, and the core only ever sees a Claims value after this."""
    sub = payload.get("sub")
    provider = payload.get("provider")
    email = payload.get("email")
    name = payload.get("name")
    iat = payload.get("iat")
    exp = payload.get("exp")
    if not isinstance(sub, str) or not sub:
        raise ValueError("token sin sub")
    if not isinstance(provider, str) or not provider:
        raise ValueError("token sin provider")
    if not isinstance(email, str) or "@" not in email:
        raise ValueError("token sin email válido")
    if not isinstance(name, str):
        raise TypeError("token sin name")
    if not isinstance(iat, int) or isinstance(iat, bool):
        raise TypeError("token sin iat")
    if not isinstance(exp, int) or isinstance(exp, bool):
        raise TypeError("token sin exp")
    return Claims(sub=sub, provider=provider, email=email, name=name, iat=iat, exp=exp)


def is_expired(claims: Claims, now: datetime) -> bool:
    """Pure: expiry is a comparison of two values the caller supplies."""
    return int(now.timestamp()) >= claims.exp


def map_provider_profile(
    provider: str,
    profile: Mapping[str, object],
    *,
    subject_field: str,
    email_field: str,
    name_field: str,
) -> ProviderIdentity:
    """Pure: a provider's raw profile dict becomes the app's identity. The
    field names come from the provider's registry entry, so adding a
    provider is a config change, not a code change."""
    subject = profile.get(subject_field)
    email = profile.get(email_field)
    name = profile.get(name_field)
    if not isinstance(subject, str) or not subject:
        raise ValueError(f"el perfil de {provider} no trae {subject_field}")
    if not isinstance(email, str) or "@" not in email:
        raise ValueError(f"el perfil de {provider} no trae un email válido")
    display = name if isinstance(name, str) and name.strip() else email.split("@")[0]
    return ProviderIdentity(
        provider=provider, subject=subject, email=email, name=display
    )


def parse_provider_name(raw: str, known: Collection[str]) -> str:
    """Parse at the boundary: a provider name from the URL is only valid if
    it is one of the configured providers the shell passes in."""
    if raw in known:
        return raw
    raise ValueError(f"proveedor desconocido: {raw}")


def verify_oauth_state(expected: str | None, received: str | None) -> bool:
    """Pure: the state round-trip check. Constant-time compare, and an
    empty or missing value never matches."""
    if not expected or not received:
        return False
    return hmac.compare_digest(expected, received)


def suggest_username(name: str | None, email: str | None) -> str:
    """Pure: a username from the provider profile. The name wins; the email
    local part is the fallback; 'user' is the last resort. The shell
    uniquifies the suggestion against the database."""
    base = (name or "").strip() or (email or "").split("@")[0]
    slug = _USERNAME_CHARS.sub("", base.lower().replace(" ", ""))
    return slug[:20] or "user"
