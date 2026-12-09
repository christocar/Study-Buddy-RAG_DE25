# test_frontend_config.py - pydantic-settings checks the frontend settings (#94)

import pytest
from pydantic import ValidationError

from study_buddy.frontend.config import Settings


def test_bad_settings_stop_the_start():
    # no key is fine: the check is off locally
    assert Settings(_env_file=None).API_KEY is None

    with pytest.raises(ValidationError):
        Settings(_env_file=None, API_URL="backend:8000")  # no http://
    with pytest.raises(ValidationError):
        Settings(_env_file=None, API_KEY="too-short")
