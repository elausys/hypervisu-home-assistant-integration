"""Ventilation."""

import math
from typing import Any, override

from homeassistant.components.fan import FanEntity, FanEntityFeature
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
    """Add the fans."""
    entry.runtime_data.async_add_platform(Platform.FAN, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuFan(hub, device)] if device.category == "fan" else []


class HyperVisuFan(HyperVisuEntity, FanEntity):
    """A ventilation unit with speeds, an automatic mode and a boost."""

    role = "fan"
    _attr_translation_key = "ventilation"

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Work out what this unit can do."""
        self._speeds = device.attributes["speeds"]
        features = FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
        if self._speeds:
            features |= FanEntityFeature.SET_SPEED
            self._attr_speed_count = self._speeds
        if presets := device.attributes["presets"]:
            features |= FanEntityFeature.PRESET_MODE
            self._attr_preset_modes = presets
        self._attr_supported_features = features
        super().__init__(hub, device)

    @property
    @override
    def is_on(self) -> bool | None:
        """Unknown until the server has heard from the unit."""
        return self.values.get("power")

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_preset_mode = self.values.get("preset")
        level = self.values.get("level")
        if level:
            self._attr_percentage = round(level * 100 / self._speeds)
        else:
            # On its own the unit chooses a speed, which it does not tell.
            self._attr_percentage = 0 if self.values.get("power") is False else None

    @override
    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn on, at a speed or in a mode if one is given."""
        if preset_mode is not None:
            await self.async_set_preset_mode(preset_mode)
        elif percentage is not None:
            await self.async_set_percentage(percentage)
        else:
            await self._command("power", True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._command("power", False)

    @override
    async def async_set_percentage(self, percentage: int) -> None:
        """Set the speed: the lowest one that gives at least this much."""
        if percentage == 0:
            await self.async_turn_off()
        else:
            # A third of 100 is written as 33: that is still the first speed.
            await self._command(
                "level",
                min(
                    self._speeds,
                    max(1, math.ceil((percentage - 1) * self._speeds / 100)),
                ),
            )

    @override
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Automatic or boost."""
        await self._command("preset", preset_mode)
