"""Shutters and blinds."""

from typing import Any, override

from homeassistant.components.cover import (
    ATTR_POSITION,
    ATTR_TILT_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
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
    """Add the shutters."""
    entry.runtime_data.async_add_platform(Platform.COVER, _entities, async_add_entities)


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuCover(hub, device)] if device.category == "shutter" else []


class HyperVisuCover(HyperVisuEntity, CoverEntity):
    """A shutter. Positions count 100 as open, here and in the messages."""

    role = "cover"

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Work out what this shutter can do."""
        position = device.attributes.get("position") or {}
        self._reported = bool(position.get("reported"))
        features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
        if not position.get("discrete"):
            features |= CoverEntityFeature.SET_POSITION
        if "stop" in device.capabilities:
            features |= CoverEntityFeature.STOP
        if "tilt" in device.capabilities:
            features |= (
                CoverEntityFeature.OPEN_TILT
                | CoverEntityFeature.CLOSE_TILT
                | CoverEntityFeature.SET_TILT_POSITION
            )
        self._attr_supported_features = features
        self._attr_device_class = (
            CoverDeviceClass.BLIND
            if "tilt" in device.capabilities
            else CoverDeviceClass.SHUTTER
        )
        # Without feedback both buttons stay usable: nobody knows where it is.
        self._attr_assumed_state = not self._reported
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        position = self.values.get("position")
        self._attr_current_cover_position = position
        self._attr_current_cover_tilt_position = self.values.get("tilt")
        self._attr_is_closed = None if position is None else position == 0
        moving = self.values.get("moving")
        self._attr_is_opening = moving == "opening"
        self._attr_is_closing = moving == "closing"

    @override
    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open completely."""
        await self._command("position", 100)

    @override
    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close completely."""
        await self._command("position", 0)

    @override
    async def async_set_cover_position(self, **kwargs: Any) -> None:
        """Move to a position."""
        await self._command("position", kwargs[ATTR_POSITION])

    @override
    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop."""
        await self._command("stop", True)

    @override
    async def async_open_cover_tilt(self, **kwargs: Any) -> None:
        """Open the slats."""
        await self._command("tilt", 100)

    @override
    async def async_close_cover_tilt(self, **kwargs: Any) -> None:
        """Close the slats."""
        await self._command("tilt", 0)

    @override
    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        """Turn the slats to a position."""
        await self._command("tilt", kwargs[ATTR_TILT_POSITION])
