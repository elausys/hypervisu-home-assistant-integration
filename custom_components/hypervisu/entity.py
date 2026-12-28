"""What all HyperVisu entities have in common."""

from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import MANUFACTURER
from .hub import Device, HyperVisuHub


class HyperVisuEntity(Entity):
    """An entity of a device offered by a HyperVisu server."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    # The entity stands for the whole device and takes its name.
    _attr_name = None

    # Last part of the unique id: a device can have several entities.
    role: str

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Describe the device to the registry."""
        self.hub = hub
        self.device = device
        self._attr_unique_id = f"{hub.serial}_{device.id}_{self.role}"
        self._attr_device_info = DeviceInfo(
            identifiers={hub.identifier(device.id)},
            manufacturer=MANUFACTURER,
            model=f"HyperVisu {device.category}",
            name=device.name,
            suggested_area=device.room,
            via_device_id=hub.device_id,
        )
        self._update()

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

    async def _command(self, capability: str, value: Any) -> None:
        await self.hub.async_command(self.device.id, capability, value)
