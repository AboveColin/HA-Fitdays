"""Setup, polling, and what happens when the cloud refuses."""

from __future__ import annotations

import pytest
from fitdays import FitdaysAuthError, FitdaysNetworkError
from homeassistant.config_entries import ConfigEntryState

from custom_components.fitdays import entry_data_from_session, session_from_entry

from .conftest import ADA, SESSIONS
from .helpers import poll, state

ALL_BACKENDS = pytest.mark.parametrize("backend", list(SESSIONS), indirect=True)


@ALL_BACKENDS
async def test_setup_and_unload(hass, setup_integration) -> None:
    assert setup_integration.state is ConfigEntryState.LOADED
    assert state(hass, ADA, "weight").state == "70.4"
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    assert setup_integration.state is ConfigEntryState.NOT_LOADED


@ALL_BACKENDS
async def test_a_session_survives_the_config_entry(backend, config_entry) -> None:
    """A field that is lost here logs the user out at the next restart."""
    assert session_from_entry(config_entry) == SESSIONS[backend]
    assert entry_data_from_session(session_from_entry(config_entry)) == dict(config_entry.data)


async def test_an_entry_from_before_the_backend_key(hass, config_entry) -> None:
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    data = entry_data_from_session(SESSIONS["fitdays"])
    del data["backend"]
    assert session_from_entry(MockConfigEntry(domain="fitdays", data=data)) == SESSIONS["fitdays"]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (FitdaysAuthError("refused"), ConfigEntryState.SETUP_ERROR),
        (FitdaysNetworkError("down"), ConfigEntryState.SETUP_RETRY),
    ],
)
async def test_a_failed_first_poll(hass, client, config_entry, error, expected) -> None:
    client.get_sync.side_effect = error
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is expected
    # Only a refused login asks the user to log in again.
    asks_for_login = bool(hass.config_entries.flow.async_progress_by_handler("fitdays"))
    assert asks_for_login is (expected is ConfigEntryState.SETUP_ERROR)


async def test_an_outage_and_the_recovery(hass, setup_integration, client, account) -> None:
    client.get_sync.side_effect = FitdaysNetworkError("down")
    await poll(hass)
    assert state(hass, ADA, "weight").state == "unavailable"
    client.get_sync.side_effect = account.sync
    await poll(hass)
    assert state(hass, ADA, "weight").state == "70.4"
