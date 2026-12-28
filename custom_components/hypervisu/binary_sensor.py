"""Contacts, motion detectors and other yes-or-no readings."""

from typing import Any, override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory, Platform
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
    """Add the binary sensors."""
    entry.runtime_data.async_add_platform(
        Platform.BINARY_SENSOR, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [
        HyperVisuBinarySensor(hub, device, part) for part in parts(device, "binary")
    ]


class HyperVisuBinarySensor(HyperVisuPart, BinarySensorEntity):
    """Something that is so, or not."""

    def __init__(self, hub: HyperVisuHub, device: Device, part: dict[str, Any]) -> None:
        """Describe what is detected."""
        self._attr_device_class = known_class(
            BinarySensorDeviceClass, part.get("class")
        )
        if self._attr_device_class is BinarySensorDeviceClass.PROBLEM and not part.get(
            "main"
        ):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        super().__init__(hub, device, part)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_is_on = self.part_value
