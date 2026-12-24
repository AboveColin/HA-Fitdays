"""Login, re-login and the messages for a login that fails."""

from __future__ import annotations

import logging

import pytest
from fitdays import (
    FitdaysAPIError,
    FitdaysAuthError,
    FitdaysNetworkError,
    FitdaysValidationError,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.fitdays import entry_data_from_session
from custom_components.fitdays.const import DOMAIN

from .conftest import SESSIONS

PASSWORD = "secret-password"


def form(backend: str) -> dict:
    return {"backend": backend, "email": " ada@example.com ", "password": PASSWORD, "country": "NL"}


async def start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})


@pytest.mark.parametrize(
    ("backend", "unique_id"),
    [("fitdays_v2", "v2_1000001"), ("fitdays_plus", "plus_1000001"), ("fitdays", "1000001")],
    indirect=["backend"],
)
async def test_a_login_creates_an_entry(hass, client, backend, unique_id) -> None:
    flow = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], form(backend))
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == unique_id
    assert result["data"] == entry_data_from_session(SESSIONS[backend])
    assert PASSWORD not in str(result["data"])
    assert client.login_mock.await_args.args == ("ada@example.com", PASSWORD)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (FitdaysAuthError("login failed: wrong (code 20002)"), "invalid_auth"),
        (FitdaysNetworkError("down"), "cannot_connect"),
        (FitdaysValidationError("blank"), "invalid_auth"),
        (FitdaysAPIError("odd"), "unknown"),
    ],
)
async def test_a_failed_login_can_be_tried_again(hass, client, error, message) -> None:
    client.login_mock.side_effect = error
    flow = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], form("fitdays_v2"))
    assert (result["type"], result["errors"]) == (FlowResultType.FORM, {"base": message})

    client.login_mock.side_effect = None
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], form("fitdays_v2"))
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_the_reason_of_a_refused_login_is_logged_without_secrets(
    hass, client, caplog: pytest.LogCaptureFixture
) -> None:
    client.login_mock.side_effect = FitdaysAuthError("login failed: wrong (code 20002)")
    flow = await start(hass)
    with caplog.at_level(logging.WARNING):
        await hass.config_entries.flow.async_configure(flow["flow_id"], form("fitdays_v2"))
    assert "fitdays_v2 login refused: login failed: wrong (code 20002)" in caplog.text
    assert PASSWORD not in caplog.text
    assert "ada@example.com" not in caplog.text


async def test_the_same_account_cannot_be_added_twice(hass, setup_integration) -> None:
    flow = await start(hass)
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], form("fitdays_v2"))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "already_configured")


async def test_a_new_login_after_the_session_ended(hass, setup_integration, client) -> None:
    """The phone app ends the session of Home Assistant, so this happens often."""
    flow = await setup_integration.start_reauth_flow(hass)
    assert flow["step_id"] == "reauth_confirm"
    given = {k: v for k, v in form("fitdays_v2").items() if k in flow["data_schema"].schema}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], given)
    await hass.async_block_till_done()
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "reauth_successful")
