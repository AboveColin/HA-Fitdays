"""Diagnostics end up in public issues, so they must not name anyone."""

from __future__ import annotations

import json

import pytest

from custom_components.fitdays.diagnostics import async_get_config_entry_diagnostics

from .conftest import SESSIONS


@pytest.mark.parametrize("backend", list(SESSIONS), indirect=True)
async def test_no_secret_and_no_measurement(hass, setup_integration) -> None:
    diagnostics = await async_get_config_entry_diagnostics(hass, setup_integration)
    text = json.dumps(diagnostics, default=str)
    for private in ("secret-", "ada@example.com", "Ada", "Ben", "70.4", "18.4", "2000001"):
        assert private not in text, private
    first = diagnostics["profiles"][0]
    assert first["measurements"] == 2
    assert first["latest"]["fields_present"]["body_fat_pct"] is True
