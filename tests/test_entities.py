"""Each kind of device: what Home Assistant shows, and what it sends."""

import asyncio
from typing import Any
from unittest.mock import patch

import pytest

from homeassistant.const import (
    ATTR_ENTITY_ID,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from .conftest import Until
from .fake_server import SERIAL, FakeServer

ROOM = "living_room"


@pytest.mark.parametrize(
    ("entity_id", "state", "attributes"),
    [
        (f"light.{ROOM}_lamp", "off", {"supported_color_modes": ["onoff"]}),
        (f"light.{ROOM}_dimmer", "on", {"supported_color_modes": ["brightness"], "brightness": 102}),
        (f"light.{ROOM}_white", "off", {"min_color_temp_kelvin": 2700, "max_color_temp_kelvin": 6500}),
        (f"light.{ROOM}_colour", "on", {"supported_color_modes": ["hs"], "hs_color": (120, 50), "brightness": 255}),
        ("switch.kitchen_socket", "on", {}),
        (f"cover.{ROOM}_shutter", "open", {"current_position": 30, "device_class": "shutter"}),
        (f"cover.{ROOM}_blind", "closing", {"current_position": 0, "current_tilt_position": 20, "device_class": "blind"}),
        (f"cover.{ROOM}_screen", STATE_UNKNOWN, {"assumed_state": True}),
        (
            f"climate.{ROOM}_thermostat",
            "heat",
            {
                "current_temperature": 20.5, "temperature": 21, "preset_mode": "comfort", "hvac_modes": ["heat"],
                "min_temp": 15, "max_temp": 25, "target_temp_step": 0.5,
            },
        ),
        (f"climate.{ROOM}_radiator", "heat", {"min_temp": 5, "max_temp": 25}),
        (f"climate.{ROOM}_airco", "cool", {"hvac_modes": ["off", "heat", "cool", "heat_cool"], "temperature": 24}),
        (f"fan.{ROOM}_ventilation", "on", {"percentage": 67, "preset_modes": ["auto", "boost"], "preset_mode": None}),
        (f"fan.{ROOM}_extractor", "off", {}),
        (
            f"media_player.{ROOM}_music",
            "playing",
            {
                "volume_level": 0.35, "is_volume_muted": False, "source": "Radio", "source_list": ["Radio", "Streaming"],
                "media_title": "A song", "media_artist": "A singer",
            },
        ),
        (f"media_player.{ROOM}_speaker", "on", {"volume_level": 0.1}),
        (f"binary_sensor.{ROOM}_window", "on", {"device_class": "opening"}),
        (
            f"sensor.{ROOM}_outside",
            "12.5",
            {"device_class": "temperature", "unit_of_measurement": "°C", "state_class": "measurement"},
        ),
        ("sensor.meter_power", "350", {"device_class": "power", "state_class": "measurement"}),
        ("sensor.meter_energy", "1234.5", {"device_class": "energy", "state_class": "total_increasing"}),
        ("sensor.meter_flow", "2", {}),
        (f"number.{ROOM}_level", "20", {"min": 0, "max": 50, "step": 0.1, "unit_of_measurement": "%"}),
        (f"button.{ROOM}_gate", STATE_UNKNOWN, {}),
        (f"switch.{ROOM}_charger", "on", {}),
        (f"binary_sensor.{ROOM}_charger_charging", "on", {"device_class": "battery_charging"}),
        (f"binary_sensor.{ROOM}_charger_fault", "off", {"device_class": "problem"}),
        (f"number.{ROOM}_charger_charging_current", "16", {"min": 6, "max": 32, "device_class": "current"}),
        (f"lock.{ROOM}_front_door", "locked", {}),
        (f"alarm_control_panel.{ROOM}_alarm", "disarmed", {"code_format": "number", "code_arm_required": False}),
        (f"alarm_control_panel.{ROOM}_cellar_alarm", STATE_UNAVAILABLE, {}),
        ("scene.all_off", STATE_UNKNOWN, {}),
    ],
)  # fmt: skip
async def test_states(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    entity_id: str,
    state: str,
    attributes: dict[str, Any],
) -> None:
    """The state the server sent, in the words of Home Assistant."""
    shown = hass.states.get(entity_id)
    assert shown is not None, sorted(hass.states.async_entity_ids())
    assert shown.state == state
    assert {key: shown.attributes.get(key) for key in attributes} == attributes


async def test_every_entity(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """All have a unique id that starts with the server's serial number."""
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == 30
    assert len({(item.domain, item.unique_id) for item in entities}) == 30
    assert all(item.unique_id.startswith(f"{SERIAL}_") for item in entities)
    assert all(item.has_entity_name for item in entities)
    categories = {
        item.entity_id: item.entity_category
        for item in entities
        if item.entity_category
    }
    assert categories == {
        f"binary_sensor.{ROOM}_charger_fault": EntityCategory.DIAGNOSTIC
    }


LIGHT, COVER, CLIMATE, FAN, MEDIA, ALARM = (
    "light",
    "cover",
    "climate",
    "fan",
    "media_player",
    "alarm_control_panel",
)


@pytest.mark.parametrize(
    ("domain", "service", "name", "data", "sent"),
    [
        (LIGHT, "turn_on", "lamp", {}, [("w1", "power", True)]),
        (LIGHT, "turn_off", "lamp", {}, [("w1", "power", False)]),
        (LIGHT, "turn_on", "dimmer", {"brightness_pct": 60}, [("w2", "brightness", 60)]),
        # The lowest brightness does not turn it off.
        (LIGHT, "turn_on", "dimmer", {"brightness": 1}, [("w2", "brightness", 1)]),
        (LIGHT, "turn_on", "white", {"color_temp_kelvin": 4000}, [("w3", "color_temperature", 4000), ("w3", "power", True)]),
        (
            LIGHT, "turn_on", "white", {"color_temp_kelvin": 4000, "brightness_pct": 50},
            [("w3", "color_temperature", 4000), ("w3", "brightness", 50)],
        ),
        (LIGHT, "turn_on", "colour", {"hs_color": [10, 20]}, [("w4", "color", {"hue": 10, "saturation": 20})]),
        (LIGHT, "turn_on", "colour", {"brightness_pct": 30}, [("w4", "color", {"brightness": 30})]),
        (LIGHT, "turn_on", "colour", {}, [("w4", "power", True)]),
        (COVER, "open_cover", "shutter", {}, [("w6", "position", 100)]),
        (COVER, "close_cover", "shutter", {}, [("w6", "position", 0)]),
        (COVER, "set_cover_position", "shutter", {"position": 45}, [("w6", "position", 45)]),
        (COVER, "stop_cover", "shutter", {}, [("w6", "stop", True)]),
        (COVER, "open_cover_tilt", "blind", {}, [("w7", "tilt", 100)]),
        (COVER, "close_cover_tilt", "blind", {}, [("w7", "tilt", 0)]),
        (COVER, "set_cover_tilt_position", "blind", {"tilt_position": 25}, [("w7", "tilt", 25)]),
        (CLIMATE, "set_temperature", "thermostat", {"temperature": 22.5}, [("w9", "setpoint", 22.5)]),
        (CLIMATE, "set_preset_mode", "thermostat", {"preset_mode": "night"}, [("w9", "preset", "night")]),
        # It has one mode only: nothing to send.
        (CLIMATE, "set_hvac_mode", "thermostat", {"hvac_mode": "heat"}, []),
        (
            CLIMATE, "set_temperature", "airco", {"temperature": 25, "hvac_mode": "heat"},
            [("w11", "mode", "heat"), ("w11", "setpoint", 25)],
        ),
        (CLIMATE, "set_hvac_mode", "airco", {"hvac_mode": "heat_cool"}, [("w11", "mode", "auto")]),
        (CLIMATE, "set_hvac_mode", "airco", {"hvac_mode": "off"}, [("w11", "power", False)]),
        (CLIMATE, "turn_on", "airco", {}, [("w11", "power", True)]),
        (CLIMATE, "turn_off", "airco", {}, [("w11", "power", False)]),
        (FAN, "turn_on", "ventilation", {}, [("w12", "power", True)]),
        (FAN, "turn_on", "ventilation", {"percentage": 33}, [("w12", "level", 1)]),
        (FAN, "turn_on", "ventilation", {"preset_mode": "boost"}, [("w12", "preset", "boost")]),
        (FAN, "set_percentage", "ventilation", {"percentage": 100}, [("w12", "level", 3)]),
        (FAN, "set_percentage", "ventilation", {"percentage": 0}, [("w12", "power", False)]),
        (FAN, "turn_off", "ventilation", {}, [("w12", "power", False)]),
        (MEDIA, "turn_on", "music", {}, [("w14", "power", True)]),
        (MEDIA, "turn_off", "music", {}, [("w14", "power", False)]),
        (MEDIA, "volume_set", "music", {"volume_level": 0.42}, [("w14", "volume", 42)]),
        (MEDIA, "volume_mute", "music", {"is_volume_muted": True}, [("w14", "mute", True)]),
        (MEDIA, "media_play", "music", {}, [("w14", "play", True)]),
        (MEDIA, "media_pause", "music", {}, [("w14", "play", False)]),
        (MEDIA, "media_stop", "music", {}, [("w14", "play", False)]),
        (MEDIA, "media_next_track", "music", {}, [("w14", "skip", "next")]),
        (MEDIA, "media_previous_track", "music", {}, [("w14", "skip", "previous")]),
        (MEDIA, "select_source", "music", {"source": "Streaming"}, [("w14", "source", "Streaming")]),
        ("number", "set_value", "level", {"value": 12.5}, [("w19", "value", 12.5)]),
        ("number", "set_value", "charger_charging_current", {"value": 10}, [("w21", "charging_current", 10)]),
        ("button", "press", "gate", {}, [("w20", "press", True)]),
        ("switch", "turn_off", "charger", {}, [("w21", "charge", False)]),
        ("switch", "turn_on", "charger", {}, [("w21", "charge", True)]),
        ("lock", "lock", "front_door", {}, [("w22", "locked", True)]),
        ("lock", "unlock", "front_door", {}, [("w22", "locked", False)]),
        (ALARM, "alarm_arm_away", "alarm", {}, [("w23", "alarm", "arm")]),
        (ALARM, "alarm_arm_home", "alarm", {}, [("w23", "alarm", "partial_arm")]),
        (ALARM, "alarm_disarm", "alarm", {"code": "1234"}, [("w23", "alarm", "disarm", "1234")]),
    ],
)  # fmt: skip
async def test_commands(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    domain: str,
    service: str,
    name: str,
    data: dict[str, Any],
    sent: list[tuple[Any, ...]],
) -> None:
    """What the server receives."""
    await hass.services.async_call(
        domain,
        service,
        {ATTR_ENTITY_ID: f"{domain}.{ROOM}_{name}", **data},
        blocking=True,
    )
    received = [
        (
            item["id"],
            item["capability"],
            item["value"],
            *([item["code"]] if "code" in item else []),
        )
        for item in server.commands
    ]
    assert received == sent
    assert all(item["op"] == "set" for item in server.commands)


async def test_scene(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """A scenario starts."""
    await hass.services.async_call(
        "scene", "turn_on", {ATTR_ENTITY_ID: "scene.all_off"}, blocking=True
    )
    assert [
        (item["id"], item["capability"], item["value"]) for item in server.commands
    ] == [("s1", "run", True)]


@pytest.mark.parametrize(("service", "value"), [("turn_on", True), ("turn_off", False)])
async def test_switch(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    service: str,
    value: bool,
) -> None:
    """A switch that is a device of its own."""
    await hass.services.async_call(
        "switch", service, {ATTR_ENTITY_ID: "switch.kitchen_socket"}, blocking=True
    )
    assert [
        (item["id"], item["capability"], item["value"]) for item in server.commands
    ] == [("w5", "power", value)]


async def test_colour_temperature_while_on(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, until: Until
) -> None:
    """The light is on already: only the colour temperature is sent."""
    await server.change("w3", power=True, brightness=80, color_temperature=3000)
    await until(lambda: hass.states.get(f"light.{ROOM}_white").state == "on")
    await hass.services.async_call(
        LIGHT,
        "turn_on",
        {ATTR_ENTITY_ID: f"light.{ROOM}_white", "color_temp_kelvin": 5000},
        blocking=True,
    )
    assert [item["capability"] for item in server.commands] == ["color_temperature"]


@pytest.mark.parametrize(
    ("device", "entity_id", "state", "expected"),
    [
        ("w6", f"cover.{ROOM}_shutter", {"position": 0}, "closed"),
        (
            "w6",
            f"cover.{ROOM}_shutter",
            {"position": 50, "moving": "opening"},
            "opening",
        ),
        ("w9", f"climate.{ROOM}_thermostat", {"thermostat_mode": "cool"}, "cool"),
        ("w11", f"climate.{ROOM}_airco", {"power": False, "mode": "cool"}, "off"),
        ("w11", f"climate.{ROOM}_airco", {}, STATE_UNKNOWN),
        ("w12", f"fan.{ROOM}_ventilation", {}, STATE_UNKNOWN),
        ("w14", f"media_player.{ROOM}_music", {"power": False}, "off"),
        ("w14", f"media_player.{ROOM}_music", {"playing": False}, "paused"),
        ("w14", f"media_player.{ROOM}_music", {}, STATE_UNKNOWN),
        ("w17", f"sensor.{ROOM}_outside", {}, STATE_UNKNOWN),
        ("w22", f"lock.{ROOM}_front_door", {"locked": False}, "unlocked"),
        (
            "w23",
            f"alarm_control_panel.{ROOM}_alarm",
            {"alarm": "triggered"},
            "triggered",
        ),
        (
            "w23",
            f"alarm_control_panel.{ROOM}_alarm",
            {"alarm": "partial"},
            "armed_home",
        ),
        ("w23", f"alarm_control_panel.{ROOM}_alarm", {}, STATE_UNKNOWN),
        ("w1", f"light.{ROOM}_lamp", {"online": False}, STATE_UNAVAILABLE),
    ],
)
async def test_changes(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    until: Until,
    device: str,
    entity_id: str,
    state: dict[str, Any],
    expected: str,
) -> None:
    """A change in HyperVisu shows at once; what is not known is unknown."""
    await server.change(device, **state)
    await until(lambda: hass.states.get(entity_id).state == expected)


async def _turn_on_lamp(hass: HomeAssistant) -> None:
    await hass.services.async_call(
        LIGHT, "turn_on", {ATTR_ENTITY_ID: f"light.{ROOM}_lamp"}, blocking=True
    )


@pytest.mark.parametrize(
    "error",
    ["out_of_range", "not_supported", "unknown_device", "code_required", "bad_code"],
)
async def test_refused(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, error: str
) -> None:
    """What was asked is wrong."""
    server.error = {"error": error, "range": {"min": 1, "max": 2}}
    with pytest.raises(ServiceValidationError) as raised:
        await _turn_on_lamp(hass)
    assert raised.value.translation_key == error
    assert raised.value.translation_placeholders == {"device": "Lamp"}


@pytest.mark.parametrize(
    ("error", "key"), [("unreachable", "unreachable"), ("something_new", "failed")]
)
async def test_failed(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    error: str,
    key: str,
) -> None:
    """The command could not be carried out."""
    server.error = {"error": error}
    with pytest.raises(HomeAssistantError) as raised:
        await _turn_on_lamp(hass)
    assert not isinstance(raised.value, ServiceValidationError)
    assert raised.value.translation_key == key


async def test_no_answer(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The server says nothing."""
    server.error = None
    with (
        patch("custom_components.hypervisu.client.COMMAND_TIMEOUT", 0.05),
        pytest.raises(HomeAssistantError) as raised,
    ):
        await _turn_on_lamp(hass)
    assert raised.value.translation_key == "no_answer"


async def test_connection_lost_during_a_command(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, until: Until
) -> None:
    """The user does not have to wait for the time to run out."""
    server.error = None
    task = hass.async_create_task(_turn_on_lamp(hass))

    async with asyncio.timeout(5):
        while not server.commands:
            await asyncio.sleep(0.01)
        await server.stop()
        with pytest.raises(HomeAssistantError) as raised:
            await task
    assert raised.value.translation_key == "cannot_connect"
    # Nothing is sent while there is no connection.
    with pytest.raises(HomeAssistantError) as raised:
        await entry.runtime_data.async_command("gone", "power", True)
    assert raised.value.translation_key == "cannot_connect"
    assert raised.value.translation_placeholders == {"device": "gone"}
