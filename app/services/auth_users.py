"""Shell: link a provider identity to an app user, in one transaction.

One account per verified email: if a user with the provider's email already
exists (a demo user, or an account from another provider), the social
identity is linked to that account instead of creating a duplicate. The
provider email is verified by the provider, so this is account linking,
not a takeover vector for this app. A new account gets a username
suggested by the core, uniquified here against the database.
"""

import secrets

from sqlmodel import Session, col, select

from core.auth import ProviderIdentity, suggest_username
from models.user import User


def find_or_create_user(session: Session, identity: ProviderIdentity) -> User:
    """One transaction: look up by (provider, subject), else by email, else
    create. The caller commits; this function only stages the change."""
    user = session.exec(
        select(User).where(
            col(User.provider) == identity.provider,
            col(User.provider_subject) == identity.subject,
        )
    ).first()
    if user is not None:
        return user

    user = session.exec(
        select(User).where(col(User.email) == identity.email)
    ).first()
    if user is not None:
        user.provider = identity.provider
        user.provider_subject = identity.subject
        session.add(user)
        return user

    username = _unique_username(session, suggest_username(identity.name, identity.email))
    user = User(
        username=username,
        email=identity.email,
        # Social accounts have no password: the stored value is a random
        # placeholder nobody knows. This app has no password-login route,
        # so the value is never checked.
        password=secrets.token_hex(32),
        provider=identity.provider,
        provider_subject=identity.subject,
    )
    session.add(user)
    return user


def _unique_username(session: Session, base: str) -> str:
    """Shell loop: the core suggests, the database decides. Suffixes
    -2, -3, ... until the name is free."""
    candidate = base
    suffix = 2
    while (
        session.exec(select(User).where(col(User.username) == candidate)).first()
        is not None
    ):
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate
