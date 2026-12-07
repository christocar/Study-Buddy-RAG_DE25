"""
The frontend's settings. All env reading for the frontend happens here (#94).

Read from .env when you run it locally.
pydantic-settings checks the values when the page starts, so a broken setting
stops the frontend with a clear error instead of failing later.
"""

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # where the backend is. HttpUrl stops the start if http:// or https:// is missing
    API_URL: HttpUrl = HttpUrl("http://localhost:8000")

    # optional: no key means no header, and the backend check is off locally.
    # If it is set, it must be at least 32 characters, same as the key we make with
    # python -c "import secrets; print(secrets.token_urlsafe(32))"
    API_KEY: str | None = Field(default=None, min_length=32)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # .env has the backend's keys too, so skip what we don't use
        extra="ignore",
        # API_KEY= (empty) counts as not set, instead of a too short key
        env_ignore_empty=True,
    )


settings = Settings()
