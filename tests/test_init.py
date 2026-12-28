"""Set-up, unloading, the connection and the list of devices."""

import asyncio
from collections.abc import Callable
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from custom_components.hypervisu.const import CONF_KEY, DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_TOKEN, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from pytest_homeassistant.common import MockConfigEntry

from .conftest import Until
from .devices import DEVICES, device
from .fake_server import SERIAL, FakeServer, make_certificate

type MakeEntry = Callable[..., MockConfigEntry]

# aiohttp starts its heartbeat timer again when the server answers our closing message.
# It fires once, on a closed connection, and does nothing.
heartbeat_left_by_aiohttp = pytest.mark.parametrize("expected_lingering_timers", [True])


def _device(
    hass: HomeAssistant, entry: MockConfigEntry, key: str
) -> dr.DeviceEntry | None:
    return dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, f"{SERIAL}_{key}"), entry.entry_id
    )


async def test_load_and_unload(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The entry loads, says which version it is, and leaves nothing open when it unloads."""
    assert entry.state is ConfigEntryState.LOADED
    manifest = json.loads(
        (
            Path(__file__).parents[1] / "custom_components/hypervisu/manifest.json"
        ).read_text(encoding="utf-8")
    )
    assert server.hellos == [
        {"type": "hello", "token": server.token, "version": manifest["version"]}
    ]
    assert hass.states.get("light.living_room_lamp").state == STATE_OFF

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get("light.living_room_lamp").state == STATE_UNAVAILABLE
    assert not server._sockets

    assert await hass.config_entries.async_setup(entry.entry_id)
    assert hass.states.get("light.living_room_lamp").state == STATE_OFF


async def test_devices_and_areas(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Each device sits behind the server, in the area of its room."""
    hub = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, SERIAL), entry.entry_id
    )
    assert hub is not None
    assert (hub.name, hub.serial_number, hub.sw_version) == (
        "Test home",
        SERIAL,
        "5.0.0",
    )
    socket = _device(hass, entry, "w5")
    assert socket is not None
    assert (socket.name, socket.manufacturer, socket.model) == (
        "Socket",
        "Elausys",
        "HyperVisu switch",
    )
    assert socket.via_device_id == hub.id
    area = ar.async_get(hass).async_get_area(socket.area_id or "")
    assert area is not None
    assert area.name == "Kitchen"
    # Something this version does not know gives no device.
    assert _device(hass, entry, "w25") is None


async def test_encrypted(
    hass: HomeAssistant, tls_server: FakeServer, make_entry: MakeEntry
) -> None:
    """With a key, the connection is encrypted and the server's own certificate is accepted."""
    entry = make_entry(tls_server)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED


async def test_other_key(
    hass: HomeAssistant, tls_server: FakeServer, make_entry: MakeEntry, tmp_path: Path
) -> None:
    """A server with another key is not trusted, and does not receive the token."""
    _, other = make_certificate(tmp_path)
    entry = make_entry(tls_server, **{CONF_KEY: other})
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert not tls_server.hellos
    assert [
        flow["context"]["source"] for flow in hass.config_entries.flow.async_progress()
    ] == [SOURCE_REAUTH]


async def test_server_away_at_start(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """Home Assistant tries again later."""
    entry = make_entry(server)
    await server.stop()
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "server_not_ready"


async def test_token_refused_at_start(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """Home Assistant asks to pair again."""
    entry = make_entry(server, **{CONF_TOKEN: "old"})
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "not_authorized"
    assert [
        flow["context"]["source"] for flow in hass.config_entries.flow.async_progress()
    ] == [SOURCE_REAUTH]


@heartbeat_left_by_aiohttp
async def test_versions_do_not_match(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """A repair says so, and goes away once they match."""
    entry = make_entry(server)
    server.api = 2
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "unsupported_version"
    issues = ir.async_get(hass)
    issue = issues.async_get_issue(DOMAIN, f"unsupported_version_{entry.entry_id}")
    assert issue is not None
    assert issue.config_entry_id == entry.entry_id
    assert issue.translation_placeholders == {"name": "Test home", "version": "5.0.0"}

    server.api = 1
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert (
        issues.async_get_issue(DOMAIN, f"unsupported_version_{entry.entry_id}") is None
    )


async def test_connection_lost_and_back(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    until: Until,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unavailable while the server is away; each change is logged once, at info level."""
    caplog.set_level("INFO")
    await server.stop()
    await until(
        lambda: hass.states.get("light.living_room_lamp").state == STATE_UNAVAILABLE
    )
    # Long enough for several attempts.
    await asyncio.sleep(0.3)
    server.states["w1"] = {"online": True, "power": True}
    await server.start()
    await until(lambda: hass.states.get("light.living_room_lamp").state == STATE_ON)
    ours = [
        record
        for record in caplog.records
        if record.name == "custom_components.hypervisu"
    ]
    assert [record.getMessage() for record in ours if record.levelname != "DEBUG"] == [
        f"Connection to HyperVisu {SERIAL} lost",
        f"Connected to HyperVisu {SERIAL} again",
    ]
    assert {record.levelname for record in ours} <= {"DEBUG", "INFO"}


async def test_unpaired_while_running(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, until: Until
) -> None:
    """Unpaired in HyperVisu: the devices are unavailable and Home Assistant asks to pair again."""
    await server.close_sockets(4003)
    await until(lambda: hass.config_entries.flow.async_progress())
    assert hass.states.get("light.living_room_lamp").state == STATE_UNAVAILABLE
    assert [
        flow["context"]["source"] for flow in hass.config_entries.flow.async_progress()
    ] == [SOURCE_REAUTH]


@heartbeat_left_by_aiohttp
async def test_message_that_makes_no_sense(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    until: Until,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It is logged, and the connection is made again."""
    await server.send({"type": "change"})
    await until(lambda: len(server.hellos) == 2)
    await until(lambda: hass.states.get("light.living_room_lamp").state == STATE_OFF)
    assert "Unexpected error on the connection" in caplog.text


@heartbeat_left_by_aiohttp
async def test_not_text(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, until: Until
) -> None:
    """Bytes are not part of the conversation: connect again."""
    for socket in server._sockets:
        await socket.send_bytes(b"?")
    await until(lambda: len(server.hellos) == 2)
    await until(lambda: hass.states.get("light.living_room_lamp").state == STATE_OFF)


async def test_devices_come_and_go(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, until: Until
) -> None:
    """New, renamed, changed and removed devices are followed without a reload."""
    renamed = {**server.devices[0], "name": "Reading lamp"}
    more = {**server.devices[4], "category": "light"}
    server.devices = [
        renamed,
        *server.devices[2:4],
        more,
        device("w30", "New lamp", "light", "power"),
    ]
    server.states["w30"] = {"online": True, "power": True}
    await server.send({"type": "change", "id": "w30", "state": server.states["w30"]})
    await server.send_devices()
    await until(lambda: hass.states.get("light.living_room_new_lamp"))

    assert hass.states.get("light.living_room_new_lamp").state == STATE_ON
    changed = _device(hass, entry, "w1")
    assert changed is not None
    assert changed.name == "Reading lamp"
    # The entity keeps its identity.
    assert hass.states.get("light.living_room_lamp").name == "Reading lamp"
    # The socket has become a light.
    assert hass.states.get("switch.kitchen_socket") is None
    assert hass.states.get("light.kitchen_socket").state == STATE_ON
    assert _device(hass, entry, "w2") is None
    assert hass.states.get("light.living_room_dimmer") is None
    assert er.async_get(hass).async_get("light.living_room_dimmer") is None


async def test_device_gone_while_home_assistant_was_off(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """What disappeared in the meantime is removed at the next start."""
    assert await hass.config_entries.async_unload(entry.entry_id)
    server.devices = server.devices[:1]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _device(hass, entry, "w1") is not None
    assert _device(hass, entry, "w2") is None
    assert [
        item.entity_id
        for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        )
    ] == ["light.living_room_lamp"]


async def test_disabled_entity(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, until: Until
) -> None:
    """An entity the user disabled does not get in the way when its device goes."""
    er.async_get(hass).async_update_entity(
        "light.living_room_lamp", disabled_by=er.RegistryEntryDisabler.USER
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("light.living_room_lamp") is None
    server.devices = server.devices[1:]
    await server.send_devices()
    await until(lambda: _device(hass, entry, "w1") is None)
    assert er.async_get(hass).async_get("light.living_room_lamp") is None


async def test_opening_takes_too_long(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """A server that accepts the connection and then says nothing."""
    entry = make_entry(server)

    async def nothing(*args: object) -> None:
        return None

    with (
        patch.object(server, "_answer", nothing),
        patch("custom_components.hypervisu.client.OPENING_TIMEOUT", 0.05),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


def test_every_kind_is_covered() -> None:
    """The test devices include each category the integration knows."""
    assert {item["category"] for item in DEVICES} >= {
        "light", "switch", "shutter", "thermostat", "air_conditioner", "fan", "audio", "sensor", "meter",
        "number", "button", "charger", "lock", "alarm", "scene",
    }  # fmt: skip
