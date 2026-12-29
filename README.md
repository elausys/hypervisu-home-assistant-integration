# HyperVisu for Home Assistant

> Control the devices of a HyperVisu server from Home Assistant, as standard entities.

[![Marketplace](https://img.shields.io/badge/HA%20Marketplace-integration-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.11%2B-41BDF5.svg)
[![Validate](https://github.com/elausys/hypervisu-home-assistant-integration/actions/workflows/validate.yml/badge.svg)](https://github.com/elausys/hypervisu-home-assistant-integration/actions/workflows/validate.yml)
![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)

[HyperVisu](https://elausys.com/en/hypervisu) by Elausys visualises and controls homes and buildings on KNX,
Modbus, BACnet, MQTT and other systems. This integration brings its devices and scenes into Home Assistant:
in dashboards and automations, and with voice assistants such as Assist. It works over the local network,
without a cloud account.

## Features

| HyperVisu | Home Assistant |
|---|---|
| Light, dimmer, tunable white, RGB | Light |
| Switch | Switch |
| Shutter, blind | Cover, with position and slats |
| Thermostat, air conditioning | Climate |
| Ventilation | Fan |
| Audio | Media player |
| Scenario, automation with a manual trigger | Scene |
| Inputs, meters | Binary sensor, sensor |
| Analog output, push button | Number, button |
| Charging station | Switch, charging current and sensors |
| Door lock, alarm | Lock, alarm control panel |

- The server is **found by itself**; a code of 8 digits pairs it.
- Rooms become areas.
- Changes arrive at once: nothing is polled.
- New devices appear and removed ones disappear without a restart.
- Devices that HyperVisu got from Home Assistant are left out, so nothing appears twice.
- 13 languages.

> [!IMPORTANT]
> Locks, alarms and the scenes that act on them are only offered when the administrator allows it in
> HyperVisu. Everybody who can use that Home Assistant can then control them, also by voice.

## Requirements

- Home Assistant 2026.11 or later, on the HyperVisu server itself or on another machine of the same local
  network.
- **HyperVisu server 3.2.0 or later**, the first version with the *Home Assistant bridge*. The set-up tells you
  when the server needs an update.

<!-- ha-marketplace:exclude-start -->
## Installation

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=elausys&repository=hypervisu-home-assistant-integration&category=integration)

Select the button above, or open **Settings → Marketplace → Add from link** and enter
`elausys/hypervisu-home-assistant-integration`. Then select **Install**.

By hand: copy `custom_components/hypervisu` into the `custom_components` folder of your Home Assistant
configuration and restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Set up

1. In the HyperVisu admin panel, open **Services → Applications → Home Assistant bridge**, switch it on and
   choose **Pair a Home Assistant**. A code appears.
2. In Home Assistant, open **Settings → Devices & services** and select **Add** beside the discovered server.
   If it is not there, use this button and enter its address:

   [![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=hypervisu)
3. Enter the code.

On the same HyperVisu page you choose what is offered, and end the access of a Home Assistant.

## Documentation and support

- [Documentation](https://github.com/elausys/hypervisu-home-assistant-integration/blob/main/docs/hypervisu.md): all functions, examples, known
  limitations, troubleshooting, removal.
- [Changes](https://github.com/elausys/hypervisu-home-assistant-integration/blob/main/CHANGELOG.md) and [contributing](https://github.com/elausys/hypervisu-home-assistant-integration/blob/main/CONTRIBUTING.md).
- Questions about HyperVisu itself: [elausys.com](https://elausys.com/en/support). Faults of this integration:
  [issues](https://github.com/elausys/hypervisu-home-assistant-integration/issues).

## License

Apache-2.0, see [LICENSE](https://github.com/elausys/hypervisu-home-assistant-integration/blob/main/LICENSE).
