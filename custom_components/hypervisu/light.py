"""Lights and dimmers."""

from typing import Any, override

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HyperVisuEntity
from .hub import Device, HyperVisuConfigEntry, HyperVisuHub

PARALLEL_UPDATES = 0


async def async_setup_entry(hass: HomeAssistant, entry: HyperVisuConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    """Add the lights."""
    entry.runtime_data.async_add_platform(Platform.LIGHT, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuLight(hub, device)] if device.category == "light" else []


class HyperVisuLight(HyperVisuEntity, LightEntity):
    """A light, with or without brightness."""

    role = "light"

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Set the colour mode."""
        mode = ColorMode.BRIGHTNESS if "brightness" in device.capabilities else ColorMode.ONOFF
        self._attr_color_mode = mode
        self._attr_supported_color_modes = {mode}
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_is_on = self.values.get("power")
        percent = self.values.get("brightness")
        self._attr_brightness = None if percent is None else round(percent * 255 / 100)

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, at the given brightness if there is one."""
        if ATTR_BRIGHTNESS in kwargs and self._attr_color_mode is ColorMode.BRIGHTNESS:
            # Never 0: that would turn it off.
            await self._command("brightness", max(1, round(kwargs[ATTR_BRIGHTNESS] * 100 / 255)))
        else:
            await self._command("power", True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._command("power", False)
