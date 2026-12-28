"""Switches."""

from typing import Any, override

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HyperVisuEntity
from .hub import Device, HyperVisuConfigEntry, HyperVisuHub

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: HyperVisuConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    """Add the switches."""
    entry.runtime_data.async_add_platform(Platform.SWITCH, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuSwitch(hub, device)] if device.category == "switch" else []


class HyperVisuSwitch(HyperVisuEntity, SwitchEntity):
    """A switch."""

    role = "switch"

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_is_on = self.values.get("power")

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        await self._command("power", True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._command("power", False)
