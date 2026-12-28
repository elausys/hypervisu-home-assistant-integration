"""The link between a HyperVisu server and the entities of Home Assistant."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
import random
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .client import HyperVisuClient, HyperVisuError, NotAuthorized
from .const import DOMAIN, LOGGER, MANUFACTURER

if TYPE_CHECKING:
    from .entity import HyperVisuEntity

type HyperVisuConfigEntry = ConfigEntry[HyperVisuHub]
type Factory = Callable[["HyperVisuHub", "Device"], list["HyperVisuEntity"]]

RETRY_FIRST = 2
RETRY_MAX = 30

# Reasons that have their own message; any other one is shown as "failed".
COMMAND_ERRORS = {"cannot_connect", "no_answer", "unreachable"}
# What was asked is wrong; nothing failed.
REFUSALS = {
    "out_of_range",
    "not_supported",
    "unknown_device",
    "code_required",
    "bad_code",
}


@dataclass(frozen=True)
class Device:
    """A device as the server describes it."""

    id: str
    name: str
    room: str | None
    category: str
    capabilities: frozenset[str]
    attributes: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_message(cls, data: dict[str, Any]) -> Device:
        """Read one device of the `devices` message."""
        return cls(
            id=data["id"],
            name=data["name"],
            room=data.get("room"),
            category=data["category"],
            capabilities=frozenset(data.get("capabilities") or ()),
            attributes=data.get("attributes") or {},
        )

    def works_like(self, other: Device) -> bool:
        """Tell whether only the name or the room is different."""
        return (self.category, self.capabilities, self.attributes) == (
            other.category,
            other.capabilities,
            other.attributes,
        )


@callback
def async_report_version(
    hass: HomeAssistant,
    entry: HyperVisuConfigEntry,
    error: HyperVisuError | None = None,
) -> None:
    """Show under Repairs that the server and the integration do not match, until they do."""
    issue_id = f"unsupported_version_{entry.entry_id}"
    if error is None:
        ir.async_delete_issue(hass, DOMAIN, issue_id)
    elif error.code == "unsupported_version":
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            config_entry_id=entry.entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="unsupported_version",
            translation_placeholders={
                "name": entry.title,
                "version": str(error.details.get("server") or "?"),
            },
        )


class HyperVisuHub:
    """Keeps the devices and states of one server, and its connection."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HyperVisuConfigEntry,
        client: HyperVisuClient,
        serial: str,
        version: str,
    ) -> None:
        """Prepare the hub; `async_connect` does the work."""
        self.hass = hass
        self.entry = entry
        self.serial = serial
        self.connected = False
        self.server_version = ""
        self.devices: dict[str, Device] = {}
        self.states: dict[str, dict[str, Any]] = {}
        self._client = client
        self._version = version
        self._platforms: dict[
            Platform, tuple[Factory, AddConfigEntryEntitiesCallback]
        ] = {}
        # (platform, device id) -> entities
        self._entities: dict[tuple[Platform, str], list[HyperVisuEntity]] = {}
        self._device_id: str | None = None
        self._apply_lock = asyncio.Lock()

    @property
    def device_id(self) -> str | None:
        """The server itself in the device registry."""
        return self._device_id

    def identifier(self, device_id: str) -> tuple[str, str]:
        """Identifier of a device in the device registry."""
        return (DOMAIN, f"{self.serial}_{device_id}")

    # ----------------------------------------------------------- connection

    async def async_connect(self) -> None:
        """Connect for the first time. Raises when it does not work."""
        welcome, devices, states = await self._client.async_open(self._version)
        self._set_all(welcome, devices, states)

    def _set_all(
        self,
        welcome: dict[str, Any],
        devices: list[dict[str, Any]],
        states: dict[str, dict[str, Any]],
    ) -> None:
        async_report_version(self.hass, self.entry)
        self.server_version = welcome.get("version") or ""
        self.devices = {data["id"]: Device.from_message(data) for data in devices}
        self.states = states
        self.connected = True
        server = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.entry.entry_id,
            identifiers={(DOMAIN, self.serial)},
            manufacturer=MANUFACTURER,
            model="HyperVisu server",
            name=welcome.get("name") or "HyperVisu",
            serial_number=self.serial,
            sw_version=self.server_version or None,
        )
        self._device_id = server.id

    async def async_run(self) -> None:
        """Listen, and connect again whenever the connection is lost."""
        delay = RETRY_FIRST
        while True:
            try:
                if not self.connected:
                    welcome, devices, states = await self._client.async_open(
                        self._version
                    )
                    self._set_all(welcome, devices, states)
                    LOGGER.info("Connected to HyperVisu %s again", self.serial)
                    await self._async_apply()
                delay = RETRY_FIRST
                await self._client.async_listen(self._on_message)
            except NotAuthorized:
                self._set_disconnected()
                self.entry.async_start_reauth(self.hass)
                return
            except HyperVisuError as err:
                if self.connected:
                    LOGGER.info("Connection to HyperVisu %s lost", self.serial)
                else:
                    LOGGER.debug(
                        "HyperVisu %s does not answer: %s", self.serial, err.code
                    )
                async_report_version(self.hass, self.entry, err)
                self._set_disconnected()
                await self._client.async_close()
            except Exception:  # noqa: BLE001
                LOGGER.exception(
                    "Unexpected error on the connection to HyperVisu %s", self.serial
                )
                self._set_disconnected()
                await self._client.async_close()
            await asyncio.sleep(delay + random.uniform(0, 1))  # noqa: S311
            delay = min(delay * 2, RETRY_MAX)

    async def async_close(self) -> None:
        """Close the connection for good."""
        self.connected = False
        await self._client.async_close()

    @callback
    def _set_disconnected(self) -> None:
        if not self.connected:
            return
        self.connected = False
        self._write_states()

    # ------------------------------------------------------------- messages

    @callback
    def _on_message(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind == "change":
            device_id = message["id"]
            self.states[device_id] = message["state"]
            self._write_states(device_id)
        elif kind == "devices":
            self.devices = {
                data["id"]: Device.from_message(data) for data in message["devices"]
            }
            self.entry.async_create_task(
                self.hass, self._async_apply(), "hypervisu devices"
            )

    @callback
    def _write_states(self, only: str | None = None) -> None:
        for (_, device_id), entities in self._entities.items():
            if only is None or device_id == only:
                for entity in entities:
                    entity.async_refresh()

    # ------------------------------------------------------------- entities

    @callback
    def async_add_platform(
        self,
        platform: Platform,
        factory: Factory,
        async_add_entities: AddConfigEntryEntitiesCallback,
    ) -> None:
        """A platform is ready: give it its entities, now and for later devices."""
        self._platforms[platform] = (factory, async_add_entities)
        self._add_missing(platform)

    @callback
    def _add_missing(self, platform: Platform) -> None:
        factory, async_add_entities = self._platforms[platform]
        added: list[HyperVisuEntity] = []
        for device in self.devices.values():
            if (platform, device.id) in self._entities:
                continue
            if entities := factory(self, device):
                self._entities[(platform, device.id)] = entities
                added.extend(entities)
        if added:
            async_add_entities(added)

    async def _async_apply(self) -> None:
        """Bring the entities in line with the list of devices."""
        async with self._apply_lock:
            for key in list(self._entities):
                platform, device_id = key
                device = self.devices.get(device_id)
                if device and all(
                    entity.device.works_like(device) for entity in self._entities[key]
                ):
                    for entity in self._entities[key]:
                        entity.device = device
                    continue
                for entity in self._entities.pop(key):
                    if entity.hass:
                        await entity.async_remove()
            for platform in self._platforms:
                self._add_missing(platform)
            self.async_clean_registries()
            self._write_states()

    @callback
    def async_clean_registries(self) -> None:
        """Follow names, and forget what the server no longer offers."""
        entities = er.async_get(self.hass)
        expected = {
            (platform, entity.unique_id)
            for (platform, _), items in self._entities.items()
            for entity in items
        }
        for entity in er.async_entries_for_config_entry(entities, self.entry.entry_id):
            if (entity.domain, entity.unique_id) not in expected:
                entities.async_remove(entity.entity_id)

        devices = dr.async_get(self.hass)
        shown = {
            self.identifier(device_id): self.devices[device_id]
            for _, device_id in self._entities
        }
        for entry in dr.async_entries_for_config_entry(devices, self.entry.entry_id):
            if entry.id == self._device_id:
                continue
            device = next(
                (
                    shown[identifier]
                    for identifier in entry.identifiers
                    if identifier in shown
                ),
                None,
            )
            if device is None:
                devices.async_remove_device(entry.id)
            elif entry.name != device.name:
                devices.async_update_device(entry.id, name=device.name)

    # ------------------------------------------------------------- commands

    async def async_command(
        self, device_id: str, capability: str, value: Any, code: str | None = None
    ) -> None:
        """Carry out a command, or tell the user why it failed."""
        try:
            await self._client.async_command(device_id, capability, value, code)
        except HyperVisuError as err:
            placeholders = {
                "device": self.devices[device_id].name
                if device_id in self.devices
                else device_id
            }
            if err.code in REFUSALS:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=err.code,
                    translation_placeholders=placeholders,
                ) from err
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=err.code if err.code in COMMAND_ERRORS else "failed",
                translation_placeholders=placeholders,
            ) from err
