"""Switches."""

from typing import Any, override

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HyperVisuEntity, HyperVisuPart, parts
from .hub import Device, HyperVisuConfigEntry, HyperVisuHub

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HyperVisuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switches."""
    entry.runtime_data.async_add_platform(
        Platform.SWITCH, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    if device.category == "switch":
        return [HyperVisuSwitch(hub, device)]
    return [HyperVisuPartSwitch(hub, device, part) for part in parts(device, "switch")]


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


class HyperVisuPartSwitch(HyperVisuPart, SwitchEntity):
    """A switch that is part of a device, such as the one of a car charger."""

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_is_on = self.part_value

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        await self._command(self.role, True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._command(self.role, False)
