"""Older weigh-ins become long-term statistics."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from .conftest import ADA, NOW
from .helpers import entity_id


async def test_the_history_is_imported(recorder_mock, hass, setup_integration) -> None:
    await async_wait_recording_done(hass)
    weight = entity_id(hass, "sensor", ADA, "weight")
    rows = await get_instance(hass).async_add_executor_job(
        statistics_during_period, hass, NOW - timedelta(days=10), None, {weight}, "hour", None,
        {"mean"},
    )
    assert [round(row["mean"], 1) for row in rows[weight]] == [71.0, 70.4]
