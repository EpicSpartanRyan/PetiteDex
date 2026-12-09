from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str
    email: str
    password: str
    # Social login (nullable: the demo users predate auth and keep working).
    # provider is the registry name ("google", "facebook"); provider_subject
    # is the provider-side stable user id (Google `sub`, Facebook `id`).
    provider: str | None = Field(default=None)
    provider_subject: str | None = Field(default=None)
