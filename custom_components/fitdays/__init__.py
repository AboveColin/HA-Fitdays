"""The Fitdays integration."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)

try:
    from fitdays import (
        FitdaysClient,
        FitdaysPlusClient,
        FitdaysV2Client,
        PlusSession,
        Session,
        V2Session,
    )
    from fitdays.exceptions import FitdaysAuthError, FitdaysError
except ImportError as err:  # pragma: no cover - handled by manifest requirements
    _LOGGER.error("Failed to import the fitdays package: %s", err)
    raise

from .backends import entry_backend
from .const import (
    CIRCUMFERENCE_PARTS,
    BACKEND_FITDAYS,
    BACKEND_PLUS,
    BACKEND_V2,
    CONF_ACCESS_CODE,
    CONF_ACCESS_SIGN,
    CONF_ACCESS_TOKEN_EXPIRES_AT,
    CONF_ACCOUNT_ID,
    CONF_ACTIVE_SUID,
    CONF_API_BASE,
    CONF_BACKEND,
    CONF_CLIENT_ID,
    CONF_COUNTRY,
    CONF_EMAIL,
    CONF_LANGUAGE,
    CONF_PASSWORD_HASH,
    CONF_REFRESH_TOKEN,
    CONF_REFRESH_TOKEN_EXPIRES_AT,
    CONF_TIMEZONE,
    CONF_TOKEN,
    CONF_UID,
    DOMAIN,
    HISTORY_DAYS,
)
from .statistics import async_import_history

PLATFORMS: list[Platform] = [Platform.EVENT, Platform.SENSOR]

# Scales are weighed at most a handful of times a day, so there is nothing to
# gain from polling hard.
SCAN_INTERVAL = timedelta(minutes=30)


AnySession = Session | PlusSession | V2Session
AnyClient = FitdaysClient | FitdaysPlusClient | FitdaysV2Client

CLIENT_CLASSES: dict[str, type[AnyClient]] = {
    BACKEND_FITDAYS: FitdaysClient,
    BACKEND_PLUS: FitdaysPlusClient,
    BACKEND_V2: FitdaysV2Client,
}


def session_from_entry(entry: ConfigEntry) -> AnySession:
    """Rebuild the client session from the config-entry data."""
    data = entry.data
    if entry_backend(data) == BACKEND_V2:
        return V2Session(
            access_token=data.get(CONF_TOKEN),
            access_token_expires_at=data.get(CONF_ACCESS_TOKEN_EXPIRES_AT),
            refresh_token=data.get(CONF_REFRESH_TOKEN),
            refresh_token_expires_at=data.get(CONF_REFRESH_TOKEN_EXPIRES_AT),
            account_id=data.get(CONF_ACCOUNT_ID),
            email=data.get(CONF_EMAIL),
            client_id=data.get(CONF_CLIENT_ID),
            api_base=data.get(CONF_API_BASE),
            country=data.get(CONF_COUNTRY),
            language=data.get(CONF_LANGUAGE),
            timezone=data.get(CONF_TIMEZONE),
        )
    if entry_backend(data) == BACKEND_PLUS:
        return PlusSession(
            token=data.get(CONF_TOKEN),
            account_id=data.get(CONF_ACCOUNT_ID),
            email=data.get(CONF_EMAIL),
            access_code=data.get(CONF_ACCESS_CODE),
            access_sign=data.get(CONF_ACCESS_SIGN),
            client_id=data.get(CONF_CLIENT_ID),
            api_base=data.get(CONF_API_BASE),
            country=data.get(CONF_COUNTRY),
            language=data.get(CONF_LANGUAGE),
        )
    return Session(
        token=data.get(CONF_TOKEN),
        refresh_token=data.get(CONF_REFRESH_TOKEN),
        uid=data.get(CONF_UID),
        active_suid=data.get(CONF_ACTIVE_SUID),
        email=data.get(CONF_EMAIL),
        password_hash=data.get(CONF_PASSWORD_HASH),
        api_base=data.get(CONF_API_BASE),
        country=data.get(CONF_COUNTRY),
        language=data.get(CONF_LANGUAGE),
    )


def entry_data_from_session(session: AnySession) -> dict[str, Any]:
    """Flatten a client session back into config-entry data."""
    if isinstance(session, V2Session):
        return {
            CONF_BACKEND: BACKEND_V2,
            CONF_TOKEN: session.access_token,
            CONF_ACCESS_TOKEN_EXPIRES_AT: session.access_token_expires_at,
            CONF_REFRESH_TOKEN: session.refresh_token,
            CONF_REFRESH_TOKEN_EXPIRES_AT: session.refresh_token_expires_at,
            CONF_ACCOUNT_ID: session.account_id,
            CONF_EMAIL: session.email,
            CONF_CLIENT_ID: session.client_id,
            CONF_API_BASE: session.api_base,
            CONF_COUNTRY: session.country,
            CONF_LANGUAGE: session.language,
            CONF_TIMEZONE: session.timezone,
        }
    if isinstance(session, PlusSession):
        return {
            CONF_BACKEND: BACKEND_PLUS,
            CONF_TOKEN: session.token,
            CONF_ACCOUNT_ID: session.account_id,
            CONF_EMAIL: session.email,
            CONF_ACCESS_CODE: session.access_code,
            CONF_ACCESS_SIGN: session.access_sign,
            CONF_CLIENT_ID: session.client_id,
            CONF_API_BASE: session.api_base,
            CONF_COUNTRY: session.country,
            CONF_LANGUAGE: session.language,
        }
    return {
        CONF_BACKEND: BACKEND_FITDAYS,
        CONF_TOKEN: session.token,
        CONF_REFRESH_TOKEN: session.refresh_token,
        CONF_UID: session.uid,
        CONF_ACTIVE_SUID: session.active_suid,
        CONF_EMAIL: session.email,
        CONF_PASSWORD_HASH: session.password_hash,
        CONF_API_BASE: session.api_base,
        CONF_COUNTRY: session.country,
        CONF_LANGUAGE: session.language,
    }


def latest_circumferences(
    circumferences: list[Any], suid: Any
) -> dict[str, tuple[float, datetime | None]]:
    """Return the newest value of each part, and when it was measured.

    Someone who only measures the waist this week keeps the hips of last week.
    ``circumferences`` is ordered from new to old.
    """
    latest: dict[str, tuple[float, datetime | None]] = {}
    for circumference in circumferences:
        if str(circumference.suid) != str(suid):
            continue
        for part in CIRCUMFERENCE_PARTS:
            value = getattr(circumference, f"{part}_cm")
            if value is not None and part not in latest:
                latest[part] = (value, circumference.measured_at)
    return latest


class FitdaysDataUpdateCoordinator(DataUpdateCoordinator):
    """Fetch the account's measurement history on a schedule."""

    def __init__(self, hass: HomeAssistant, client: AnyClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self._circumferences: list[Any] = []

    async def _read_circumferences(self) -> None:
        """Read the tape measurements, which only Fitdays 2.0 has.

        They are an extra, so a failed read keeps the last ones and the
        weigh-ins still arrive.
        """
        if not isinstance(self.client, FitdaysV2Client):
            return
        try:
            self._circumferences = await self.client.get_body_circumferences()
        except FitdaysError as err:
            _LOGGER.debug("Fitdays tape measurements are unavailable: %s", err)

    async def _async_update_data(self) -> dict[str, Any]:
        """Pull the account and reshape it per member profile."""
        try:
            result = await self.client.get_sync(days=HISTORY_DAYS)
        except FitdaysAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FitdaysError as err:
            raise UpdateFailed(f"Error fetching Fitdays data: {err}") from err
        await self._read_circumferences()

        profiles: dict[str, dict[str, Any]] = {}
        for profile in result.profiles:
            if profile.suid is None:
                continue
            measurements = result.for_profile(profile.suid)
            profiles[str(profile.suid)] = {
                "profile": profile,
                "latest": measurements[0] if measurements else None,
                # The whole window is kept so the statistics import can read
                # it; the sensors themselves only ever look at "latest".
                "measurements": measurements,
                "count": len(measurements),
                "first_measured_at": (
                    measurements[-1].measured_at if measurements else None
                ),
                "circumferences": latest_circumferences(
                    self._circumferences, profile.suid
                ),
            }

        return {
            "profiles": profiles,
            "devices": result.devices,
            "total_measurements": len(result.measurements),
        }


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Fitdays from a config entry."""
    http_session = async_get_clientsession(hass)

    def save_session(session: AnySession) -> None:
        """
        Persist a renewed token back onto the config entry.

        For Fitdays 2.0 this is required, not a cache: each refresh invalidates
        the previous refresh token, so a restart with the old one would fail.
        """
        hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, **entry_data_from_session(session)},
        )

    session = session_from_entry(entry)
    client_class = CLIENT_CLASSES[entry_backend(entry.data)]
    client = client_class.from_session(
        session,
        http_session=http_session,
        token_updated=save_session,
    )

    coordinator = FitdaysDataUpdateCoordinator(hass, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        raise
    except UpdateFailed as err:
        raise ConfigEntryNotReady(str(err)) from err

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "client": client,
        "coordinator": coordinator,
    }

    # Deliberately no update listener: renewing a token writes back to the
    # entry, and a reload-on-update listener would turn that into a loop.
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # After the platforms are set up every sensor has an entity id, which is
    # what a statistics row is keyed by. The import itself hands the rows to
    # the recorder and returns; it does not wait for them to be written.
    await async_import_history(hass, entry)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Fitdays config entry."""
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
