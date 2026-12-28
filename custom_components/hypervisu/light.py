"""Lights and dimmers."""

from typing import Any, override

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
)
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
    """Add the lights."""
    entry.runtime_data.async_add_platform(Platform.LIGHT, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuLight(hub, device)] if device.category == "light" else []


def _percent(brightness: int) -> int:
    # Never 0: that would turn it off.
    return max(1, round(brightness * 100 / 255))


def _color_mode(device: Device) -> ColorMode:
    if "color" in device.capabilities:
        return ColorMode.HS
    if "color_temperature" in device.capabilities:
        return ColorMode.COLOR_TEMP
    return (
        ColorMode.BRIGHTNESS if "brightness" in device.capabilities else ColorMode.ONOFF
    )


class HyperVisuLight(HyperVisuEntity, LightEntity):
    """A light: on and off, brightness, white temperature or colour."""

    role = "light"

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Set the colour mode."""
        mode = _color_mode(device)
        self._attr_color_mode = mode
        self._attr_supported_color_modes = {mode}
        if mode is ColorMode.COLOR_TEMP:
            limits = device.attributes["color_temperature"]
            self._attr_min_color_temp_kelvin = limits["min"]
            self._attr_max_color_temp_kelvin = limits["max"]
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_is_on = self.values.get("power")
        percent = self.values.get("brightness")
        self._attr_brightness = None if percent is None else round(percent * 255 / 100)
        self._attr_color_temp_kelvin = self.values.get("color_temperature")
        color = self.values.get("color")
        self._attr_hs_color = (color["hue"], color["saturation"]) if color else None

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, as it was or with the given brightness and colour."""
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        if self._attr_color_mode is ColorMode.HS:
            color: dict[str, float] = {}
            if ATTR_HS_COLOR in kwargs:
                color["hue"], color["saturation"] = kwargs[ATTR_HS_COLOR]
            if brightness is not None:
                color["brightness"] = _percent(brightness)
            if color:
                # One object on the server: colour and brightness go together.
                await self._command("color", color)
                return
        elif ATTR_COLOR_TEMP_KELVIN in kwargs:
            await self._command("color_temperature", kwargs[ATTR_COLOR_TEMP_KELVIN])
            if brightness is None and self.is_on:
                return
        if brightness is not None and self._attr_color_mode is not ColorMode.ONOFF:
            await self._command("brightness", _percent(brightness))
        else:
            await self._command("power", True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._command("power", False)
