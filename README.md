# HyperVisu for Home Assistant

Control the devices of a HyperVisu server from Home Assistant, as standard entities: in dashboards,
automations, scenes and voice assistants.

## What you get

| HyperVisu | Home Assistant |
|---|---|
| Light, dimmer | `light` (on/off, brightness) |
| Switch | `switch` |
| Shutter, blind | `cover` (open, close, stop, position, slats) |

Rooms are suggested as areas. Devices that HyperVisu itself got from Home Assistant are left out.
More device types will follow.

## Requirements

- Home Assistant 2026.11 or later, on the HyperVisu server itself or on another machine of the same
  local network. The connection does not go through the cloud.
- A HyperVisu server that has the Home Assistant bridge, with this service switched on.

## Installation

1. Copy `custom_components/hypervisu` into the `custom_components` folder of your Home Assistant
   configuration, then restart Home Assistant.
2. Settings > Devices & services: HyperVisu is found by itself. If not, choose *Add integration* >
   *HyperVisu* and enter the address of the server.
3. Ask for a pairing code in HyperVisu and enter it. The code has 8 digits, works once and is valid
   for 10 minutes.

To withdraw access, remove the link in HyperVisu. Home Assistant then asks to pair again.

## Good to know

- A shutter that does not report its position is shown as *unknown*; opening, closing and stopping work.
- A device is *unavailable* while HyperVisu has no connection to its protocol.

## License

Apache-2.0
