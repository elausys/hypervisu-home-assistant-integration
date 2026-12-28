"""Diagnostics: what the server sent, without the token, names or rooms."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_KEY
from .hub import HyperVisuConfigEntry

# What somebody listens to is nobody else's business.
TO_REDACT = {"title", "artist", "source", "sources"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HyperVisuConfigEntry
) -> dict[str, Any]:
    """Return what helps to understand a problem."""
    hub = entry.runtime_data
    return {
        "connected": hub.connected,
        "encrypted": bool(entry.data.get(CONF_KEY)),
        "server_version": hub.server_version,
        "devices": [
            {
                "id": device.id,
                "category": device.category,
                "capabilities": sorted(device.capabilities),
                "attributes": async_redact_data(device.attributes, TO_REDACT),
                "state": async_redact_data(hub.states.get(device.id), TO_REDACT),
            }
            for device in hub.devices.values()
        ],
    }
