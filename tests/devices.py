"""One device of each kind, as HyperVisu describes them."""

from typing import Any


def device(
    key: str,
    name: str,
    category: str,
    *capabilities: str,
    room: str | None = "Living room",
    **attributes: Any,
) -> dict[str, Any]:
    """Describe a device."""
    return {
        "id": key,
        "name": name,
        "room": room,
        "category": category,
        "capabilities": list(capabilities),
        "attributes": attributes,
    }


METER = [
    {
        "key": "power",
        "kind": "sensor",
        "class": "power",
        "unit": "W",
        "total": False,
        "digits": 1,
    },
    {
        "key": "energy",
        "kind": "sensor",
        "class": "energy",
        "unit": "kWh",
        "total": True,
    },
    # A class of a later Home Assistant than this one.
    {
        "key": "flow",
        "kind": "sensor",
        "class": "not_known_yet",
        "unit": None,
        "total": False,
    },
]
CHARGER = [
    {"key": "charge", "kind": "switch", "main": True},
    {"key": "charging", "kind": "binary", "class": "battery_charging"},
    {"key": "error", "kind": "binary", "class": "problem"},
    {
        "key": "charging_current",
        "kind": "number",
        "class": "current",
        "unit": "A",
        "min": 6,
        "max": 32,
        "step": 1,
    },
]

DEVICES = [
    device("w1", "Lamp", "light", "power"),
    device("w2", "Dimmer", "light", "power", "brightness"),
    device(
        "w3",
        "White",
        "light",
        "power",
        "brightness",
        "color_temperature",
        color_temperature={"min": 2700, "max": 6500},
    ),
    device("w4", "Colour", "light", "power", "color"),
    device("w5", "Socket", "switch", "power", room="Kitchen"),
    device("w6", "Shutter", "shutter", "position", "stop", position={"reported": True}),
    device(
        "w7",
        "Blind",
        "shutter",
        "position",
        "stop",
        "tilt",
        position={"reported": True},
    ),
    device(
        "w8",
        "Screen",
        "shutter",
        "position",
        position={"reported": False, "discrete": True},
    ),
    device(
        "w9",
        "Thermostat",
        "thermostat",
        "setpoint",
        "preset",
        setpoint={"min": 10, "max": 30, "step": 0.5},
        presets=["comfort", "standby", "night"],
    ),
    device("w10", "Radiator", "thermostat", "setpoint", setpoint={"min": 5, "max": 25}),
    device(
        "w11",
        "Airco",
        "air_conditioner",
        "power",
        "mode",
        "setpoint",
        modes=["heat", "cool", "auto"],
        setpoint={"min": 16, "max": 30, "step": 1},
    ),
    device(
        "w12",
        "Ventilation",
        "fan",
        "power",
        "level",
        "preset",
        speeds=3,
        presets=["auto", "boost"],
    ),
    device("w13", "Extractor", "fan", "power", "preset", speeds=0, presets=[]),
    device(
        "w14",
        "Music",
        "audio",
        "power",
        "volume",
        "mute",
        "play",
        "skip",
        "source",
        sources=["Radio", "Streaming"],
    ),
    device("w15", "Speaker", "audio", "volume"),
    device(
        "w16",
        "Window",
        "sensor",
        parts=[{"key": "state", "kind": "binary", "class": "opening", "main": True}],
    ),
    device(
        "w17",
        "Outside",
        "sensor",
        parts=[
            {
                "key": "value",
                "kind": "sensor",
                "class": "temperature",
                "unit": "°C",
                "total": False,
                "main": True,
            }
        ],
    ),
    device("w18", "Meter", "meter", room=None, parts=METER),
    device(
        "w19",
        "Level",
        "number",
        "value",
        parts=[
            {
                "key": "value",
                "kind": "number",
                "class": None,
                "unit": "%",
                "min": 0,
                "max": 50,
                "step": 0.1,
                "main": True,
            }
        ],
    ),
    device(
        "w20",
        "Gate",
        "button",
        "press",
        parts=[{"key": "press", "kind": "button", "main": True}],
    ),
    device("w21", "Charger", "charger", "charge", "charging_current", parts=CHARGER),
    device("w22", "Front door", "lock", "locked"),
    device(
        "w23",
        "Alarm",
        "alarm",
        "alarm",
        actions=["arm", "partial_arm", "disarm"],
        code={"arm": False, "partial_arm": False, "disarm": True},
    ),
    device("w24", "Cellar alarm", "alarm", "alarm", actions=["disarm"], code={}),
    device("s1", "All off", "scene", "run", room=None),
    device("w25", "From the future", "teleporter"),
]

STATES: dict[str, dict[str, Any]] = {
    "w1": {"online": True, "power": False},
    "w2": {"online": True, "power": True, "brightness": 40},
    "w3": {"online": True, "power": False, "brightness": 0, "color_temperature": 3000},
    "w4": {"online": True, "power": True, "color": {"hue": 120, "saturation": 50}, "brightness": 100},
    "w5": {"online": True, "power": True},
    "w6": {"online": True, "position": 30},
    "w7": {"online": True, "position": 0, "tilt": 20, "moving": "closing"},
    "w8": {"online": True},
    "w9": {
        "online": True, "temperature": 20.5, "setpoint": 21, "thermostat_mode": "heat", "preset": "comfort",
        "limits": {"min": 15, "max": 25},
    },
    "w10": {"online": True, "temperature": 18, "setpoint": 19},
    "w11": {"online": True, "power": True, "mode": "cool", "setpoint": 24, "temperature": 26},
    "w12": {"online": True, "power": True, "level": 2},
    "w13": {"online": True, "power": False},
    "w14": {
        "online": True, "power": True, "playing": True, "volume": 35, "muted": False, "source": "Radio",
        "title": "A song", "artist": "A singer",
    },
    "w15": {"online": True, "volume": 10},
    "w16": {"online": True, "state": True},
    "w17": {"online": True, "value": 12.5},
    "w18": {"online": True, "power": 350, "energy": 1234.5, "flow": 2},
    "w19": {"online": True, "value": 20},
    "w20": {"online": True},
    "w21": {"online": True, "charge": True, "charging": True, "error": False, "charging_current": 16},
    "w22": {"online": True, "locked": True},
    "w23": {"online": True, "alarm": "disarmed"},
    "w24": {"online": False},
    "s1": {"online": True},
}  # fmt: skip
