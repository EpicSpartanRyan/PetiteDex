"""Auth tests.

Three layers, matching the architecture: the pure core gets plain unit
tests (no mocks, no setup); the token service gets real-jose tests with a
throwaway secret; the routes get a fake provider injected through the
same `Depends` seam production uses (`app.dependency_overrides`).
"""

from datetime import UTC, datetime, timedelta

import pytest

from core.auth import (
    ProviderIdentity,
    build_claims,
    claims_to_dict,
    is_expired,
    map_provider_profile,
    parse_claims,
    parse_provider_name,
    suggest_username,
    verify_oauth_state,
)
from dependencies.auth import get_providers
from main import app
from services.auth_graph import AuthSettings, build_auth_graph
from services.tokens import JoseTokenService

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
IDENTITY = ProviderIdentity(
    provider="google", subject="google-123", email="ada@example.com", name="Ada Lovelace"
)


# ---------------------------------------------------------------- core


def test_build_claims_expiry_math():
    claims = build_claims(7, IDENTITY, NOW)
    assert claims.sub == "7"
    assert claims.iat == int(NOW.timestamp())
    assert claims.exp - claims.iat == 60 * 60
    assert claims.email == "ada@example.com"


def test_parse_claims_round_trip():
    claims = build_claims(7, IDENTITY, NOW)
    assert parse_claims(claims_to_dict(claims)) == claims


def test_parse_claims_rejects_bad_shape():
    bad = claims_to_dict(build_claims(7, IDENTITY, NOW))
    del bad["sub"]
    with pytest.raises(ValueError):
        parse_claims(bad)
    bad = claims_to_dict(build_claims(7, IDENTITY, NOW))
    bad["email"] = "not-an-email"
    with pytest.raises(ValueError):
        parse_claims(bad)


def test_is_expired():
    claims = build_claims(7, IDENTITY, NOW)
    assert not is_expired(claims, NOW)
    assert not is_expired(claims, NOW + timedelta(minutes=59))
    assert is_expired(claims, NOW + timedelta(minutes=60))
    assert is_expired(claims, NOW + timedelta(hours=2))


def test_map_provider_profile_google():
    identity = map_provider_profile(
        "google",
        {"sub": "123", "email": "ada@example.com", "name": "Ada Lovelace"},
        subject_field="sub",
        email_field="email",
        name_field="name",
    )
    assert identity == ProviderIdentity(
        provider="google",
        subject="123",
        email="ada@example.com",
        name="Ada Lovelace",
    )


def test_map_provider_profile_facebook():
    identity = map_provider_profile(
        "facebook",
        {"id": "456", "email": "ada@example.com", "name": "Ada Lovelace"},
        subject_field="id",
        email_field="email",
        name_field="name",
    )
    assert identity.subject == "456"
    assert identity.provider == "facebook"


def test_map_provider_profile_missing_email():
    with pytest.raises(ValueError):
        map_provider_profile(
            "facebook",
            {"id": "456", "name": "Ada"},
            subject_field="id",
            email_field="email",
            name_field="name",
        )


def test_parse_provider_name():
    assert parse_provider_name("google", {"google", "facebook"}) == "google"
    with pytest.raises(ValueError):
        parse_provider_name("github", {"google", "facebook"})


def test_verify_oauth_state():
    assert verify_oauth_state("abc", "abc")
    assert not verify_oauth_state("abc", "def")
    assert not verify_oauth_state(None, "abc")
    assert not verify_oauth_state("abc", None)
    assert not verify_oauth_state("", "")


def test_suggest_username():
    assert suggest_username("Ada Lovelace", "ada@example.com") == "adalovelace"
    assert suggest_username(None, "grace@example.com") == "grace"
    assert suggest_username(None, None) == "user"


# ------------------------------------------------------- token service


def test_token_round_trip():
    service = JoseTokenService("test-secret")
    now = datetime.now(UTC)
    token = service.issue(7, IDENTITY, now)
    claims = service.verify(token, now)
    assert claims is not None
    assert claims.sub == "7"
    assert claims.email == "ada@example.com"


def test_token_expired():
    service = JoseTokenService("test-secret")
    issued_two_hours_ago = datetime.now(UTC) - timedelta(hours=2)
    token = service.issue(7, IDENTITY, issued_two_hours_ago)
    assert service.verify(token, datetime.now(UTC)) is None


def test_token_wrong_secret():
    service_a = JoseTokenService("secret-a")
    service_b = JoseTokenService("secret-b")
    token = service_a.issue(7, IDENTITY, datetime.now(UTC))
    assert service_b.verify(token, datetime.now(UTC)) is None


def test_token_tampered():
    service = JoseTokenService("test-secret")
    token = service.issue(7, IDENTITY, datetime.now(UTC))
    # Tamper inside the payload segment: flipping the last character of
    # the whole token would only flip base64 padding bits, which decode
    # to the same signature.
    header, payload, signature = token.split(".")
    tampered_payload = payload[:-1] + ("a" if payload[-1] != "a" else "b")
    tampered = f"{header}.{tampered_payload}.{signature}"
    assert service.verify(tampered, datetime.now(UTC)) is None


def test_token_service_rejects_empty_secret():
    with pytest.raises(ValueError):
        JoseTokenService("")


# ------------------------------------------------------- composition root


def test_auth_off_without_secret():
    graph = build_auth_graph(AuthSettings.from_env({}))
    assert graph.token_service is None
    assert graph.providers == {}


def test_auth_graph_wires_configured_providers_only():
    settings = AuthSettings.from_env(
        {
            "PETITEDEX_JWT_SECRET": "s",
            "GOOGLE_CLIENT_ID": "gid",
            "GOOGLE_CLIENT_SECRET": "gsecret",
        }
    )
    graph = build_auth_graph(settings)
    assert graph.token_service is not None
    assert list(graph.providers) == ["google"]


# ---------------------------------------------------------------- routes


class FakeOAuthProvider:
    """A test double for the OAuthProvider port: no network, fixed profile."""

    def __init__(
        self,
        email="authada@example.com",
        name="Auth Ada",
        subject="google-123",
    ):
        self._email = email
        self._name = name
        self._subject = subject

    @property
    def name(self) -> str:
        return "google"

    def authorization_url(self, state: str, redirect_uri: str) -> str:
        return f"https://fake.example/auth?state={state}"

    def fetch_profile(
        self, code: str, redirect_uri: str, state: str
    ) -> ProviderIdentity:
        return ProviderIdentity(
            provider="google",
            subject=self._subject,
            email=self._email,
            name=self._name,
        )


@pytest.fixture(autouse=True)
def _clean_cookies(client):
    client.cookies.clear()
    yield
    client.cookies.clear()
    app.dependency_overrides.pop(get_providers, None)


@pytest.fixture
def fake_google():
    """Install the fake provider; yields a factory to reinstall it with a
    different profile."""

    def install(email="authada@example.com", name="Auth Ada", subject="google-123"):
        app.dependency_overrides[get_providers] = lambda: {
            "google": FakeOAuthProvider(email, name, subject)
        }

    install()
    yield install


def _login(client):
    response = client.get("/auth/login/google", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"].startswith("https://fake.example/auth")
    state = client.cookies.get("petitedex_oauth_state")
    assert state
    return state


def _callback(client, state, code="fake-code"):
    return client.get(
        f"/auth/callback/google?code={code}&state={state}",
        follow_redirects=False,
    )


def test_login_redirects_to_provider(client, fake_google):
    state = _login(client)
    assert state


def test_login_unknown_provider(client):
    response = client.get("/auth/login/github", follow_redirects=False)
    assert response.status_code == 404


def test_callback_creates_user_and_me_works(client, fake_google):
    state = _login(client)
    response = _callback(client, state)
    assert response.status_code == 302
    assert response.headers["location"] == "/"
    assert client.cookies.get("petitedex_session")

    me = client.get("/auth/me")
    assert me.status_code == 200
    body = me.json()
    assert body["username"] == "authada"
    assert body["email"] == "authada@example.com"
    assert body["provider"] == "google"
    assert "password" not in body


def test_callback_second_login_same_user(client, fake_google):
    first_id = client.get("/auth/me").status_code  # 401 before login
    assert first_id == 401
    state = _login(client)
    assert _callback(client, state).status_code == 302
    first_user = client.get("/auth/me").json()

    client.cookies.clear()
    state = _login(client)
    assert _callback(client, state).status_code == 302
    second_user = client.get("/auth/me").json()
    assert second_user["id"] == first_user["id"]


def test_callback_links_existing_email(client, fake_google):
    created = client.post(
        "/users/",
        json={
            "username": "linkuser",
            "email": "link@example.com",
            "password": "secret",
        },
    ).json()
    fake_google(email="link@example.com", name="Link User", subject="google-999")
    state = _login(client)
    assert _callback(client, state).status_code == 302
    me = client.get("/auth/me").json()
    assert me["id"] == created["id"]
    assert me["username"] == "linkuser"
    assert me["provider"] == "google"

    users = client.get("/users/").json()
    assert len([u for u in users if u["email"] == "link@example.com"]) == 1


def test_callback_wrong_state(client, fake_google):
    _login(client)
    response = client.get(
        "/auth/callback/google?code=fake-code&state=wrong",
        follow_redirects=False,
    )
    assert response.status_code == 400


def test_callback_missing_code(client, fake_google):
    state = _login(client)
    response = client.get(
        f"/auth/callback/google?state={state}", follow_redirects=False
    )
    assert response.status_code == 400


def test_me_without_token(client):
    assert client.get("/auth/me").status_code == 401


def test_me_with_bearer_header(client, fake_google):
    state = _login(client)
    assert _callback(client, state).status_code == 302
    token = client.cookies.get("petitedex_session")
    assert token
    client.cookies.clear()
    response = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "authada@example.com"


def test_me_with_bad_token(client):
    response = client.get(
        "/auth/me", headers={"Authorization": "Bearer not-a-token"}
    )
    assert response.status_code == 401


def test_logout_clears_cookie(client, fake_google):
    state = _login(client)
    assert _callback(client, state).status_code == 302
    assert client.get("/auth/me").status_code == 200
    response = client.post("/auth/logout")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert client.get("/auth/me").status_code == 401
