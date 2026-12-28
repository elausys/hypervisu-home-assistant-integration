"""Meters, measurements and other readings."""

from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HyperVisuEntity, HyperVisuPart, known_class, parts
from .hub import Device, HyperVisuConfigEntry, HyperVisuHub

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HyperVisuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors."""
    entry.runtime_data.async_add_platform(
        Platform.SENSOR, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuSensor(hub, device, part) for part in parts(device, "sensor")]


class HyperVisuSensor(HyperVisuPart, SensorEntity):
    """A number that is measured."""

    def __init__(self, hub: HyperVisuHub, device: Device, part: dict[str, Any]) -> None:
        """Describe the number."""
        self._attr_device_class = known_class(SensorDeviceClass, part.get("class"))
        self._attr_native_unit_of_measurement = part.get("unit")
        self._attr_state_class = (
            SensorStateClass.TOTAL_INCREASING
            if part.get("total")
            else SensorStateClass.MEASUREMENT
        )
        if (digits := part.get("digits")) is not None:
            self._attr_suggested_display_precision = digits
        super().__init__(hub, device, part)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_native_value = self.part_value
