"""Values that can be set."""

from typing import Any, override

from homeassistant.components.number import NumberDeviceClass, NumberEntity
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
    """Add the numbers."""
    entry.runtime_data.async_add_platform(
        Platform.NUMBER, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuNumber(hub, device, part) for part in parts(device, "number")]


class HyperVisuNumber(HyperVisuPart, NumberEntity):
    """A number between two limits."""

    def __init__(self, hub: HyperVisuHub, device: Device, part: dict[str, Any]) -> None:
        """Describe the number."""
        self._attr_device_class = known_class(NumberDeviceClass, part.get("class"))
        self._attr_native_unit_of_measurement = part.get("unit")
        self._attr_native_min_value = part["min"]
        self._attr_native_max_value = part["max"]
        self._attr_native_step = part["step"]
        super().__init__(hub, device, part)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_native_value = self.part_value

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Set the number."""
        await self._command(self.role, value)
