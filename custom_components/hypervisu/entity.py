"""What all HyperVisu entities have in common."""

from enum import StrEnum
from typing import Any, override

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import MANUFACTURER
from .hub import Device, HyperVisuHub


class HyperVisuEntity(Entity):
    """An entity of a device offered by a HyperVisu server."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    # Last part of the unique id: a device can have several entities.
    role: str

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Describe the device to the registry."""
        self.hub = hub
        self.device = device
        self._set_name()
        self._attr_unique_id = f"{hub.serial}_{device.id}_{self.role}"
        self._attr_device_info = DeviceInfo(
            identifiers={hub.identifier(device.id)},
            manufacturer=MANUFACTURER,
            model=f"HyperVisu {device.category.replace('_', ' ')}",
            name=device.name,
            suggested_area=device.room,
            via_device_id=hub.device_id,
        )
        self._update()

    def _set_name(self) -> None:
        """The entity stands for the whole device and takes its name."""
        self._attr_name = None

    @property
    def values(self) -> dict[str, Any]:
        """The last state received. A missing key means unknown."""
        return self.hub.states.get(self.device.id, {})

    def _update(self) -> None:
        """Copy the received state into the attributes."""
        self._attr_available = self.hub.connected and self.values.get("online", False)

    @callback
    def async_refresh(self) -> None:
        """A new state came in, or the connection changed."""
        self._update()
        if self.hass and self.platform:
            self.async_write_ha_state()

    async def _command(
        self, capability: str, value: Any, code: str | None = None
    ) -> None:
        await self.hub.async_command(self.device.id, capability, value, code)


class HyperVisuPart(HyperVisuEntity):
    """One value or small control of a device, as the server describes it.

    The key of the part is its place in the state, the name of its command, its
    role in the unique id and the key of its translated name.
    """

    def __init__(self, hub: HyperVisuHub, device: Device, part: dict[str, Any]) -> None:
        """Keep the description."""
        self.part = part
        self.role = part["key"]
        super().__init__(hub, device)

    @override
    def _set_name(self) -> None:
        self._attr_translation_key = self.role
        if self.part.get("main"):
            self._attr_name = None

    @property
    def part_value(self) -> Any:
        """The last value received."""
        return self.values.get(self.role)


def parts(device: Device, kind: str) -> list[dict[str, Any]]:
    """The parts of a device that belong to one platform."""
    return [
        part for part in device.attributes.get("parts") or () if part["kind"] == kind
    ]


def known_class[T: StrEnum](classes: type[T], name: str | None) -> T | None:
    """A class this version of Home Assistant knows, or none."""
    return classes(name) if name is not None and name in classes else None
