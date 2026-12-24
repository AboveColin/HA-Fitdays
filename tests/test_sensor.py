"""Body composition and tape measurements, per person."""

from __future__ import annotations

import pytest
from fitdays import FitdaysAPIError
from homeassistant.helpers import device_registry as dr

from .conftest import ADA, BEN, tape, weigh_in
from .helpers import entity_id, poll, state


async def test_every_person_gets_their_own_values(hass, setup_integration) -> None:
    assert state(hass, ADA, "weight").state == "70.4"
    assert state(hass, ADA, "body_fat").state == "18.4"
    assert state(hass, BEN, "weight").state == "90.0"
    assert state(hass, BEN, "body_fat").state == "unknown"
    names = {
        d.name for d in dr.async_entries_for_config_entry(dr.async_get(hass), "entry1")
    }
    assert names == {"Ada", "Ben"}


async def test_a_weight_only_weigh_in_clears_the_composition(
    hass, setup_integration, account
) -> None:
    account.records.insert(0, weigh_in("r3", 0, 70.0))
    await poll(hass)
    assert state(hass, ADA, "weight").state == "70.0"
    assert state(hass, ADA, "weight").attributes["weight_only"] is True
    assert state(hass, ADA, "body_fat").state == "unknown"


async def test_a_profile_added_in_the_app_appears(hass, setup_integration, account) -> None:
    account.users.append({"accountUserId": "2000003", "nickname": "Cas"})
    account.records.append(weigh_in("c1", 0, 60.0, user="2000003"))
    await poll(hass)
    assert state(hass, "2000003", "weight").state == "60.0"
    assert entity_id(hass, "event", "2000003", "weigh_in")


async def test_no_tape_sensors_without_tape_measurements(hass, setup_integration) -> None:
    assert entity_id(hass, "sensor", ADA, "circumference_waist") is None


async def test_each_part_keeps_its_own_last_measurement(
    hass, setup_integration, client
) -> None:
    client.get_body_circumferences.return_value = [
        tape(1, waist=82), tape(8, waist=84, hip=98), tape(2, user=BEN, waist=99),
    ]
    await poll(hass)
    waist, hip = state(hass, ADA, "circumference_waist"), state(hass, ADA, "circumference_hip")
    assert (waist.state, hip.state) == ("82.0", "98.0")
    assert waist.attributes["measured_at"] == "2026-12-23T08:00:00+00:00"
    assert hip.attributes["measured_at"] == "2026-12-16T08:00:00+00:00"
    assert waist.attributes["unit_of_measurement"] == "cm"
    assert state(hass, BEN, "circumference_waist").state == "99.0"
    assert entity_id(hass, "sensor", ADA, "circumference_neck") is None


async def test_a_failed_tape_read_keeps_the_weigh_ins_and_the_last_tape(
    hass, setup_integration, client, account
) -> None:
    client.get_body_circumferences.return_value = [tape(1, waist=82)]
    await poll(hass)
    client.get_body_circumferences.side_effect = FitdaysAPIError("no such module")
    account.records.insert(0, weigh_in("r3", 0, 69.9))
    await poll(hass)
    assert state(hass, ADA, "weight").state == "69.9"
    assert state(hass, ADA, "circumference_waist").state == "82.0"


@pytest.mark.parametrize("backend", ["fitdays_plus", "fitdays"], indirect=True)
async def test_the_older_clouds_are_not_asked_for_tape_measurements(
    hass, setup_integration, client
) -> None:
    assert not hasattr(client, "get_body_circumferences")
    assert state(hass, ADA, "weight").state == "70.4"
