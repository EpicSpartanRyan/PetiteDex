"""Shell: the social-login provider registry and its Authlib adapter.

A provider is a config entry, not code: name, credentials (from env, read
once by the composition root), endpoints, scope, and the profile field
names. Adding a provider means adding one entry to PROVIDERS and its
client id/secret to the environment — the core mapping and the routes do
not change.

Endpoints are explicit constants, not OIDC discovery: the authorize URL is
built without any network call, so the login route works even before the
provider is reachable. The id_token is not validated in v1: the profile
comes from the provider's userinfo endpoint, fetched with the access token
obtained through the code exchange over TLS (see AUTH_SETUP.md).
"""

from dataclasses import dataclass
from urllib.parse import quote

import httpx2
from authlib.integrations.base_client.errors import OAuthError
from authlib.integrations.httpx_client import OAuth2Client
from authlib.oauth2 import OAuth2Error

from core.auth import ProviderIdentity, map_provider_profile

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

# Facebook's Graph API is versioned and retired on a rolling ~2-year
# schedule: the version is configuration, not a constant. Check
# developers.facebook.com/docs/graph-api/ before a deployment.
FACEBOOK_GRAPH_VERSION_DEFAULT = "v25.0"


@dataclass(frozen=True)
class ProviderConfig:
    """One provider, as data. client_id/secret arrive from the environment
    through the composition root; the rest is the provider's public
    contract."""

    name: str
    client_id: str
    client_secret: str
    authorize_url: str
    token_url: str
    userinfo_url: str
    scope: str
    subject_field: str
    email_field: str
    name_field: str
    # How the client authenticates at the token endpoint. Google accepts
    # HTTP Basic; Facebook's documented code exchange sends the secret as
    # a POST parameter.
    token_endpoint_auth_method: str = "client_secret_basic"


def google_config(client_id: str, client_secret: str) -> ProviderConfig:
    return ProviderConfig(
        name="google",
        client_id=client_id,
        client_secret=client_secret,
        authorize_url=GOOGLE_AUTHORIZE_URL,
        token_url=GOOGLE_TOKEN_URL,
        userinfo_url=GOOGLE_USERINFO_URL,
        scope="openid email profile",
        subject_field="sub",
        email_field="email",
        name_field="name",
    )


def facebook_config(
    client_id: str, client_secret: str, graph_version: str
) -> ProviderConfig:
    return ProviderConfig(
        name="facebook",
        client_id=client_id,
        client_secret=client_secret,
        authorize_url=f"https://www.facebook.com/{graph_version}/dialog/oauth",
        token_url=f"https://graph.facebook.com/{graph_version}/oauth/access_token",
        userinfo_url=f"https://graph.facebook.com/{graph_version}/me?fields=id,name,email",
        scope="email public_profile",
        subject_field="id",
        email_field="email",
        name_field="name",
        token_endpoint_auth_method="client_secret_post",
    )


class AuthlibOAuthProvider:
    """The Authlib-backed implementation of the OAuthProvider port.

    The Authlib client is built fresh for every call from the config this
    object received in its constructor: the client holds token state, so
    sharing one across requests would leak tokens between users. The
    handler never builds a client; it receives this provider, already
    assembled, from the composition root.
    """

    def __init__(self, config: ProviderConfig):
        self._config = config

    @property
    def name(self) -> str:
        return self._config.name

    def _new_client(self, redirect_uri: str) -> OAuth2Client:
        return OAuth2Client(
            client_id=self._config.client_id,
            client_secret=self._config.client_secret,
            redirect_uri=redirect_uri,
            scope=self._config.scope,
            token_endpoint_auth_method=self._config.token_endpoint_auth_method,
        )

    def authorization_url(self, state: str, redirect_uri: str) -> str:
        client = self._new_client(redirect_uri)
        url, _ = client.create_authorization_url(
            self._config.authorize_url,
            state=state,
            redirect_uri=redirect_uri,
            scope=self._config.scope,
        )
        return url

    def fetch_profile(
        self, code: str, redirect_uri: str, state: str
    ) -> ProviderIdentity:
        client = self._new_client(redirect_uri)
        try:
            # The authorization_response form makes Authlib parse the code
            # and check the state itself before the exchange.
            auth_response = (
                f"{redirect_uri}?code={quote(code)}&state={quote(state)}"
            )
            client.fetch_token(
                url=self._config.token_url,
                authorization_response=auth_response,
                state=state,
            )
            resp = client.get(self._config.userinfo_url)
            resp.raise_for_status()
            profile = resp.json()
        except (OAuth2Error, OAuthError, httpx2.HTTPError, ValueError) as exc:
            raise ProviderError(str(exc)) from exc
        if not isinstance(profile, dict):
            raise ProviderError("el proveedor no devolvió un perfil JSON")
        return map_provider_profile(
            self._config.name,
            profile,
            subject_field=self._config.subject_field,
            email_field=self._config.email_field,
            name_field=self._config.name_field,
        )


class ProviderError(Exception):
    """The provider failed (network, bad code, bad profile). The route maps
    this to a 502 without leaking the provider's details."""
