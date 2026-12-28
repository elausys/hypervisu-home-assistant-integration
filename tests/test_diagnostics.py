"""Diagnostics help without telling anything private."""

import json

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.typing import ClientSessionGenerator

from .devices import DEVICES
from .fake_server import FakeServer


async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    server: FakeServer,
    entry: MockConfigEntry,
) -> None:
    """Devices and states are there; names, rooms, the address, the token and the music are not."""
    assert await async_setup_component(hass, "diagnostics", {})
    data = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert data["connected"] is True
    assert data["encrypted"] is False
    assert data["server_version"] == "5.0.0"
    assert len(data["devices"]) == len(DEVICES)
    dimmer = next(device for device in data["devices"] if device["id"] == "w2")
    assert dimmer == {
        "id": "w2",
        "category": "light",
        "capabilities": ["brightness", "power"],
        "attributes": {},
        "state": {"online": True, "power": True, "brightness": 40},
    }
    text = json.dumps(data)
    private = [
        "Living room",
        "Lamp",
        "Front door",
        "A song",
        "A singer",
        "Radio",
        server.token,
        server.host,
    ]
    assert [word for word in private if word in text] == []
