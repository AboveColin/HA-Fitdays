"""An event for every new weigh-in."""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FitdaysDataUpdateCoordinator
from .const import DOMAIN
from .entity import FitdaysEntity, async_add_profile_entities

WEIGH_IN = "weigh_in"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add one event entity for every member profile."""
    coordinator: FitdaysDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_profile_entities(
        entry,
        coordinator,
        async_add_entities,
        lambda suid: [FitdaysWeighInEvent(coordinator, entry.entry_id, suid)],
    )


def _identity(measurement: Any) -> Any:
    """What makes a weigh-in the same one in the next poll."""
    return measurement.data_id or measurement.measured_at


class FitdaysWeighInEvent(FitdaysEntity, EventEntity):
    """Fires once for every weigh-in that appears in the cloud.

    A scale can upload an older weigh-in later, so the newest date is not enough
    to tell what is new.
    """

    _attr_translation_key = WEIGH_IN
    _attr_event_types = [WEIGH_IN]

    def __init__(
        self, coordinator: FitdaysDataUpdateCoordinator, entry_id: str, suid: str
    ) -> None:
        super().__init__(coordinator, entry_id, suid, WEIGH_IN)
        self._known = {_identity(m) for m in self._measurements}

    @property
    def _measurements(self) -> list[Any]:
        """All weigh-ins of this profile, newest first."""
        return self._profile_data.get("measurements") or []

    @callback
    def _handle_coordinator_update(self) -> None:
        """Fire for each new weigh-in, the oldest first."""
        measurements = self._measurements
        for index in reversed(range(len(measurements))):
            measurement = measurements[index]
            if _identity(measurement) in self._known:
                continue
            self._known.add(_identity(measurement))
            earlier = measurements[index + 1] if index + 1 < len(measurements) else None
            self._trigger_event(WEIGH_IN, _attributes(measurement, earlier))
            self.async_write_ha_state()
        super()._handle_coordinator_update()


def _attributes(measurement: Any, earlier: Any | None) -> dict[str, Any]:
    change = None
    if earlier is not None and None not in (measurement.weight_kg, earlier.weight_kg):
        change = round(measurement.weight_kg - earlier.weight_kg, 2)
    return {
        "measured_at": measurement.measured_at.isoformat() if measurement.measured_at else None,
        "weight_kg": measurement.weight_kg,
        "change_kg": change,
        "bmi": measurement.bmi,
        "body_fat_pct": measurement.body_fat_pct,
        "weight_only": measurement.is_weight_only,
    }
