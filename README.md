# HyperVisu for Home Assistant

Control the devices of a HyperVisu server from Home Assistant, as standard entities: in dashboards,
automations, scenes and voice assistants.

## What you get

| HyperVisu | Home Assistant |
|---|---|
| Light, dimmer, tunable white, RGB | `light` (on/off, brightness, colour temperature, colour) |
| Switch | `switch` |
| Shutter, blind | `cover` (open, close, stop, position, slats) |
| Thermostat, air conditioning | `climate` |
| Ventilation | `fan` (speeds, automatic, boost) |
| Audio | `media_player` (volume, mute, play, stop, previous, next, sources) |
| Scenario, automation that can be started by hand | `scene` |
| Digital input | `binary_sensor` |
| Analog input, meter | `sensor` |
| Analog output | `number` |
| Push button | `button` |
| Charging station | `switch` and sensors |
| Door lock | `lock` |
| Alarm | `alarm_control_panel` |

Rooms are suggested as areas. Devices that HyperVisu itself got from Home Assistant are left out, and
so are cameras, video door stations, web views and text inputs.

Door locks and alarms, and the scenes that act on them, are only there when the administrator allows
them in HyperVisu. The administrator can also leave out or rename each device.

## Requirements

- Home Assistant 2026.11 or later, on the HyperVisu server itself or on another machine of the same
  local network. The connection does not go through the cloud.
- A HyperVisu server that has the Home Assistant bridge, with this service switched on.

## Installation

1. Copy `custom_components/hypervisu` into the `custom_components` folder of your Home Assistant
   configuration, then restart Home Assistant.
2. Settings > Devices & services: HyperVisu is found by itself. If not, choose *Add integration* >
   *HyperVisu* and enter the address of the server.
3. Ask for a pairing code in the HyperVisu admin panel (Services > Home Assistant bridge) and enter it. The code has 8 digits, works once and is valid
   for 10 minutes.

To withdraw access, unpair Home Assistant on the same page. Home Assistant then asks to pair again.

## Good to know

- A shutter that does not report its position is shown as *unknown*; opening, closing and stopping work.
- A device is *unavailable* while HyperVisu has no connection to its protocol.
- An alarm that needs a code asks for it in Home Assistant. HyperVisu checks the code.
- After a restart of HyperVisu, the devices come back by themselves after about a minute.

## License

Apache-2.0
