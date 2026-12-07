"""The API key check (#94). Every router except /health uses it."""

import os

from fastapi import Header, HTTPException


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("API_KEY")

    # no key set (local and CI): the check is off
    if not expected:
        return

    # a missing key (None) or a wrong key gives 401
    if x_api_key != expected:
        raise HTTPException(status_code=401, detail="Missing or wrong API key")
