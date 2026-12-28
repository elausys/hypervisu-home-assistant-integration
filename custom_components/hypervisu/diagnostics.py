"""Diagnostics: what the server sent, without the token, names or rooms."""

from typing import Any

from homeassistant.core import HomeAssistant

from .hub import HyperVisuConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: HyperVisuConfigEntry) -> dict[str, Any]:
    """Return what helps to understand a problem."""
    hub = entry.runtime_data
    return {
        "connected": hub.connected,
        "encrypted": bool(entry.data.get("spki_sha256")),
        "server_version": hub.server_version,
        "devices": [
            {
                "id": device.id,
                "category": device.category,
                "capabilities": sorted(device.capabilities),
                "attributes": device.attributes,
                "state": hub.states.get(device.id),
            }
            for device in hub.devices.values()
        ],
    }
