"""Door locks."""

from typing import Any, override

from homeassistant.components.lock import LockEntity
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
    """Add the locks."""
    entry.runtime_data.async_add_platform(Platform.LOCK, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuLock(hub, device)] if device.category == "lock" else []


class HyperVisuLock(HyperVisuEntity, LockEntity):
    """A lock."""

    role = "lock"

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_is_locked = self.values.get("locked")

    @override
    async def async_lock(self, **kwargs: Any) -> None:
        """Lock."""
        await self._command("locked", True)

    @override
    async def async_unlock(self, **kwargs: Any) -> None:
        """Unlock."""
        await self._command("locked", False)
