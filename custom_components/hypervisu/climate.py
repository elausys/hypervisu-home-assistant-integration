"""Thermostats and air conditioners."""

from typing import Any, override

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, Platform, UnitOfTemperature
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
    """Add the thermostats and air conditioners."""
    entry.runtime_data.async_add_platform(
        Platform.CLIMATE, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [CLASSES[device.category](hub, device)] if device.category in CLASSES else []


MODES = {"heat": HVACMode.HEAT, "cool": HVACMode.COOL, "auto": HVACMode.HEAT_COOL}


class HyperVisuClimate(HyperVisuEntity, ClimateEntity):
    """What both have in common. Temperatures come in °C."""

    role = "climate"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Set the limits."""
        setpoint = device.attributes["setpoint"]
        self._attr_min_temp = setpoint["min"]
        self._attr_max_temp = setpoint["max"]
        self._attr_target_temperature_step = setpoint.get("step")
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_native_current_temperature = self.values.get("temperature")
        self._attr_native_target_temperature = self.values.get("setpoint")

    @override
    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the temperature, and the mode if one comes with it."""
        if (mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            await self.async_set_hvac_mode(mode)
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is not None:
            await self._command("setpoint", temperature)


class HyperVisuThermostat(HyperVisuClimate):
    """A room thermostat: it heats or it cools, and is never off."""

    _attr_translation_key = "thermostat"

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Add the comfort, standby and night modes."""
        self._attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
        if presets := device.attributes.get("presets"):
            self._attr_supported_features |= ClimateEntityFeature.PRESET_MODE
            self._attr_preset_modes = presets
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        mode = MODES.get(self.values.get("thermostat_mode", ""), HVACMode.HEAT)
        self._attr_hvac_mode = mode
        self._attr_hvac_modes = [mode]
        self._attr_preset_mode = self.values.get("preset")
        # They move with the mode: the night is allowed to be cooler.
        if limits := self.values.get("limits"):
            self._attr_min_temp = limits["min"]
            self._attr_max_temp = limits["max"]

    @override
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """There is only one."""

    @override
    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Comfort, standby or night."""
        await self._command("preset", preset_mode)


class HyperVisuAirConditioner(HyperVisuClimate):
    """An air conditioner."""

    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """List the modes."""
        self._attr_hvac_modes = [
            HVACMode.OFF,
            *(MODES[mode] for mode in device.attributes["modes"]),
        ]
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_hvac_mode = (
            HVACMode.OFF
            if self.values.get("power") is False
            else MODES.get(self.values.get("mode", ""))
        )

    @override
    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Choose the mode, which starts it, or turn it off."""
        if hvac_mode is HVACMode.OFF:
            await self.async_turn_off()
        else:
            await self._command(
                "mode",
                next(mode for mode, shown in MODES.items() if shown is hvac_mode),
            )

    @override
    async def async_turn_on(self) -> None:
        """Turn on in the mode it had."""
        await self._command("power", True)

    @override
    async def async_turn_off(self) -> None:
        """Turn off."""
        await self._command("power", False)


CLASSES = {
    "thermostat": HyperVisuThermostat,
    "air_conditioner": HyperVisuAirConditioner,
}
