"""Helpers shared by the tests."""

from __future__ import annotations

from homeassistant.helpers import entity_registry as er

from custom_components.fitdays.const import DOMAIN


def entity_id(hass, domain: str, person: str, key: str) -> str | None:
    """The entity of one person, or None when it does not exist."""
    return er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"entry1_{person}_{key}")


def state(hass, person: str, key: str, domain: str = "sensor"):
    found = entity_id(hass, domain, person, key)
    assert found, f"no {domain} {key} for {person}"
    return hass.states.get(found)


async def poll(hass) -> None:
    """Run one poll of the coordinator."""
    await hass.data[DOMAIN]["entry1"]["coordinator"].async_refresh()
    await hass.async_block_till_done()
