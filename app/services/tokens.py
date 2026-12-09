"""Shell: JWT signing and verification with python-jose.

The service receives its secret and configuration through the constructor
(dependency injection) and never reads the environment itself. The claims
it signs are computed by the pure core; this class only performs the
effect (sign / verify) and hands the raw payload back to the core for
parsing.
"""

from datetime import datetime

from jose import JWTError, jwt

from core.auth import (
    ACCESS_TOKEN_TTL_MINUTES,
    Claims,
    ProviderIdentity,
    build_claims,
    claims_to_dict,
    is_expired,
    parse_claims,
)


class JoseTokenService:
    """HS256 access tokens. The secret comes from the composition root, so
    a test builds this with a throwaway secret and the production secret
    never appears in code."""

    def __init__(
        self,
        secret: str,
        algorithm: str = "HS256",
        expiry_minutes: int = ACCESS_TOKEN_TTL_MINUTES,
    ):
        if not secret:
            raise ValueError("el secreto JWT no puede estar vacío")
        self._secret = secret
        self._algorithm = algorithm
        self._expiry_minutes = expiry_minutes

    def issue(
        self, user_id: int, identity: ProviderIdentity, now: datetime
    ) -> str:
        claims = build_claims(
            user_id, identity, now, ttl_minutes=self._expiry_minutes
        )
        return jwt.encode(
            claims_to_dict(claims), self._secret, algorithm=self._algorithm
        )

    def verify(self, token: str, now: datetime) -> Claims | None:
        try:
            payload = jwt.decode(
                token, self._secret, algorithms=[self._algorithm]
            )
        except JWTError:
            return None
        try:
            claims = parse_claims(payload)
        except (ValueError, TypeError):
            return None
        return None if is_expired(claims, now) else claims
