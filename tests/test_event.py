"""One event for each new weigh-in."""

from __future__ import annotations

import pytest
from homeassistant.core import callback

from .conftest import ADA, BEN, weigh_in
from .helpers import entity_id, poll, state


@pytest.fixture
def fired(hass, setup_integration) -> list[dict]:
    """The attributes of every event of Ada, in order."""
    seen: list[dict] = []

    @callback
    def record(event) -> None:
        new, old = event.data["new_state"], event.data["old_state"]
        if event.data["entity_id"] == entity_id(hass, "event", ADA, "weigh_in"):
            if new.state not in ("unavailable", "unknown", old.state) or (
                new.attributes != old.attributes
            ):
                seen.append(dict(new.attributes))

    hass.bus.async_listen("state_changed", record)
    return seen


async def test_known_weigh_ins_do_not_fire(hass, setup_integration, fired) -> None:
    await poll(hass)
    assert fired == []
    assert state(hass, ADA, "weigh_in", "event").state == "unknown"


async def test_a_new_weigh_in_fires_once_with_the_change(hass, account, fired) -> None:
    account.records.insert(0, weigh_in("r3", 0, 69.9, bmi=22.2, bodyFat=18.1))
    await poll(hass)
    await poll(hass)
    (event,) = fired
    assert event["event_type"] == "weigh_in"
    assert (event["weight_kg"], event["change_kg"]) == (69.9, -0.5)
    assert (event["body_fat_pct"], event["weight_only"]) == (18.1, False)
    assert event["measured_at"] == "2026-12-24T08:00:00+00:00"
    assert state(hass, BEN, "weigh_in", "event").state == "unknown"


async def test_two_new_weigh_ins_fire_in_order(hass, account, fired) -> None:
    account.records += [weigh_in("r4", 0, 69.5), weigh_in("r3", 0.5, 69.9)]
    await poll(hass)
    assert [(e["weight_kg"], e["change_kg"]) for e in fired] == [(69.9, -0.5), (69.5, -0.4)]


async def test_an_older_weigh_in_that_is_uploaded_late_fires(hass, account, fired) -> None:
    account.records.append(weigh_in("late", 2, 70.8))
    await poll(hass)
    assert [(e["weight_kg"], e["change_kg"]) for e in fired] == [(70.8, -0.2)]


async def test_the_first_weigh_in_has_no_change(hass, setup_integration, account) -> None:
    account.records = [r for r in account.records if r["accountUserId"] != BEN]
    await poll(hass)
    account.records.append(weigh_in("b2", 0, 88.0, user=BEN))
    await poll(hass)
    assert state(hass, BEN, "weigh_in", "event").attributes["change_kg"] is None
