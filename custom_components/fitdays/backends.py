"""Which cloud a config entry talks to, read from its data alone."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .const import (
    BACKEND_FITDAYS,
    BACKEND_PLUS,
    BACKEND_V2,
    CONF_ACCOUNT_ID,
    CONF_BACKEND,
    CONF_UID,
)


def entry_backend(data: Mapping[str, Any]) -> str:
    """The cloud an entry talks to. Entries without the key predate Fitdays+."""
    return data.get(CONF_BACKEND) or BACKEND_FITDAYS


def entry_unique_id(data: Mapping[str, Any]) -> str:
    """
    The config-entry unique id for an account.

    Each cloud numbers its accounts separately, so a Fitdays+ or Fitdays 2.0 id
    gets a prefix and cannot collide with an entry for another cloud.
    """
    if entry_backend(data) == BACKEND_PLUS:
        return f"plus_{data.get(CONF_ACCOUNT_ID)}"
    if entry_backend(data) == BACKEND_V2:
        return f"v2_{data.get(CONF_ACCOUNT_ID)}"
    return str(data.get(CONF_UID))
