"""Push buttons."""

from typing import override

from homeassistant.components.button import ButtonEntity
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
    """Add the buttons."""
    entry.runtime_data.async_add_platform(
        Platform.BUTTON, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuButton(hub, device, part) for part in parts(device, "button")]


class HyperVisuButton(HyperVisuPart, ButtonEntity):
    """A button that sends its value."""

    @override
    async def async_press(self) -> None:
        """Press."""
        await self._command(self.role, True)
