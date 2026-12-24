"""A Fitdays account with two people, behind a fake client.

The client is faked at the classes the integration builds. The models are the
real ones of the fitdays library, filled from rows in the documented shape.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from fitdays import (
    BodyCircumference,
    FitdaysClient,
    FitdaysPlusClient,
    FitdaysV2Client,
    PlusSession,
    Session,
    SyncResult,
    V2Session,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.fitdays import CLIENT_CLASSES, entry_data_from_session
from custom_components.fitdays.backends import entry_unique_id
from custom_components.fitdays.const import DOMAIN

ADA, BEN = "2000001", "2000002"
NOW = datetime(2026, 12, 24, 8, 0, tzinfo=timezone.utc)

SESSIONS = {
    "fitdays_v2": V2Session(
        access_token="secret-access", refresh_token="secret-refresh", account_id="1000001",
        email="ada@example.com", client_id="C", api_base="https://eu-api.fitdays.com", country="NL",
    ),
    "fitdays_plus": PlusSession(
        token="secret-access", account_id="1000001", email="ada@example.com",
        access_code="secret-code", access_sign="secret-sign", country="NL",
    ),
    "fitdays": Session(
        token="secret-access", refresh_token="secret-refresh", uid=1000001,
        email="ada@example.com", password_hash="secret-hash", country="NL",
    ),
}
CLASSES = {
    "fitdays_v2": FitdaysV2Client, "fitdays_plus": FitdaysPlusClient, "fitdays": FitdaysClient,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(request: pytest.FixtureRequest) -> None:
    """Load custom_components/ in every test. The recorder has to come first."""
    if "recorder_mock" in request.fixturenames:
        request.getfixturevalue("recorder_mock")
    request.getfixturevalue("enable_custom_integrations")


def weigh_in(record_id: str, days_ago: float, weight: float, user: str = ADA, **composition) -> dict:
    """One row of the weigh-in list. Without composition it is weight only."""
    return {
        "recordId": record_id,
        "accountId": "1000001",
        "accountUserId": user,
        "iotDeviceId": "300",
        "weight": weight,
        "dataAt": int((NOW - timedelta(days=days_ago)).timestamp()),
        "bodyCompositionInfo": composition or None,
    }


def tape(days_ago: float, user: str = ADA, **parts) -> BodyCircumference:
    """One set of tape measurements, in cm."""
    measured = int((NOW - timedelta(days=days_ago)).timestamp())
    return BodyCircumference.from_v2_api({"accountUserId": user, "dataAt": measured, **parts})


class Account:
    """What the cloud holds. Tests change it and refresh the coordinator."""

    def __init__(self) -> None:
        self.records = [
            weigh_in("r2", 1, 70.4, bmi=22.4, bodyFat=18.4),
            weigh_in("r1", 3, 71.0, bmi=22.6, bodyFat=18.9),
            weigh_in("b1", 2, 90.0, user=BEN, bmi=27.0),
        ]
        self.users = [
            {"accountUserId": ADA, "nickname": "Ada"},
            {"accountUserId": BEN, "nickname": "Ben"},
        ]

    async def sync(self, days: int) -> SyncResult:
        return SyncResult.from_v2_api(
            self.records, users=self.users, account_id="1000001",
            devices=[{"iotDeviceId": "300", "model": "Robi S6", "sn": "secret-serial"}],
        )


@pytest.fixture
def account() -> Account:
    return Account()


@pytest.fixture(params=["fitdays_v2"])
def backend(request: pytest.FixtureRequest) -> str:
    """The cloud under test. Tests that differ per cloud set the parameter."""
    return request.param


@pytest.fixture
def client(account: Account, backend: str) -> Generator[AsyncMock]:
    """The client that the integration gets, for a login and for a stored session."""
    fake = AsyncMock(spec=CLASSES[backend])
    fake.session = SESSIONS[backend]
    fake.get_sync.side_effect = account.sync
    if backend == "fitdays_v2":
        fake.get_body_circumferences.return_value = []
    with (
        patch.object(CLIENT_CLASSES[backend], "from_session", return_value=fake),
        patch.object(CLIENT_CLASSES[backend], "login", AsyncMock(return_value=fake)) as login,
    ):
        fake.login_mock = login
        yield fake


@pytest.fixture
def config_entry(backend: str) -> MockConfigEntry:
    data = entry_data_from_session(SESSIONS[backend])
    return MockConfigEntry(
        domain=DOMAIN, title="ada@example.com", entry_id="entry1", data=data,
        unique_id=entry_unique_id(data),
    )


@pytest.fixture
async def setup_integration(hass, client, config_entry) -> MockConfigEntry:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
