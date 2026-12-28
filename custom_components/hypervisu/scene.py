"""Scenarios, and automations that can be started by hand."""

from typing import Any, override

from homeassistant.components.scene import Scene
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HyperVisuEntity
from .hub import Device, HyperVisuConfigEntry, HyperVisuHub

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HyperVisuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the scenes."""
    entry.runtime_data.async_add_platform(Platform.SCENE, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuScene(hub, device)] if device.category == "scene" else []


class HyperVisuScene(HyperVisuEntity, Scene):
    """A scenario or an automation of the server."""

    role = "scene"

    @override
    async def async_activate(self, **kwargs: Any) -> None:
        """Start it. The server does not wait for the end."""
        await self._command("run", True)
