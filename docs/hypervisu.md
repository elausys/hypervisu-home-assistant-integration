# HyperVisu

The **HyperVisu** integration connects Home Assistant to a [HyperVisu](https://elausys.com/en/hypervisu)
server by Elausys. HyperVisu visualises and controls homes and buildings on KNX, Modbus, BACnet, MQTT
and other systems. With this integration, the devices and scenes of the server are standard entities in
Home Assistant: use them in dashboards, automations and scenes, and with voice assistants.

Home Assistant talks to the server **over the local network**. No cloud account is needed.

## Use cases

- Control the lights, shutters and heating of a KNX installation by voice, with Assist.
- Start a HyperVisu scenario from a Home Assistant automation, or together with devices that only Home
  Assistant knows.
- Show the meters of the building in the energy dashboard.
- Close the blinds when a weather service in Home Assistant announces a storm.
- Lower the setpoint of the thermostats when everybody has left.

## Supported devices

- **HyperVisu server 3.2.0 or later**, the first version with the *Home Assistant bridge*. Update an older
  server first: the set-up tells you when the server is too old.
- Home Assistant 2026.11 or later, on the HyperVisu server itself or on another machine.

One integration can connect to several servers: add each of them.

Not supported: reaching the server over the internet. The connection only works on the local network.

## Prerequisites

1. The HyperVisu server has version 3.2.0 or later.
2. Home Assistant and the HyperVisu server are on the same local network.
3. You can sign in to the HyperVisu admin panel as an administrator.
4. In the admin panel, open **Services → Applications → Home Assistant bridge** and switch it on.
   If the MQTT settings already announce the devices to Home Assistant, the page asks you to switch that
   off first: with both, each device would appear twice.
5. On the same page, choose **Pair a Home Assistant**. It shows a code of 8 digits, which works once and
   for 10 minutes.

## Set up

1. In Home Assistant, open **Settings → Devices & services**. The server appears under **Discovered**;
   select **Add**. If it is not there, choose **Add integration → HyperVisu** and enter its address.
2. Enter the pairing code.
3. Home Assistant shows the devices and proposes an area for each room of HyperVisu.

| Field | Meaning |
|---|---|
| Address | IP address or name of the server on the local network, for example `192.168.1.20`. Asked only when the server was not discovered. |
| Pairing code | The 8 digits shown on the Home Assistant bridge page of the HyperVisu admin panel. |

### Changing the address

A new address is followed by itself when the server announces it. Otherwise, choose **Reconfigure** in the
menu of the integration. The pairing stays.

### Choosing what is offered

This is done in HyperVisu, on the **Home Assistant bridge** page. For each device or scene you can leave it
out, give it another name, and correct the direction of a shutter or a sensor. Home Assistant follows at once.

**Locks and alarms** are left out by default, and so are the scenes that act on them. The administrator can
allow them with **Offer locks and alarms**. Everybody who can use that Home Assistant can then open the
locks, also by voice.

## Supported functions

| HyperVisu | Home Assistant | What you can do |
|---|---|---|
| Light, dimmer, tunable white, RGB | Light | On and off, brightness, colour temperature, colour |
| Switch | Switch | On and off |
| Shutter, blind | Cover | Open, close, stop, position, slats |
| Thermostat | Climate | Setpoint; comfort, standby and night |
| Air conditioning | Climate | On and off, heat, cool, automatic, setpoint |
| Ventilation | Fan | On and off, speeds, automatic, boost |
| Audio | Media player | On and off, volume, mute, play, stop, previous and next track, source |
| Scenario; automation with a manual trigger | Scene | Start |
| Digital input | Binary sensor | Open, motion, occupancy, water, smoke |
| Analog input, temperature sensor | Sensor | The value |
| Meter | Sensor | Power and energy, flow and volume, exported energy, state of charge |
| Analog output | Number | Set the value |
| Push button | Button | Press |
| Charging station | Switch, number, sensors, binary sensors | Start and stop, charging current; power, last charge, car connected, fault |
| Door lock (when allowed) | Lock | Lock, unlock |
| Alarm (when allowed) | Alarm control panel | Arm away, arm home (partial), disarm, with the code when the alarm asks for one |

A device only has the functions that are bound to an object in HyperVisu.

Left out on purpose:

- devices that HyperVisu itself got from Home Assistant, because they are there already;
- devices that are hidden in the HyperVisu app;
- cameras, video door stations, web pages and text inputs.

## Data updates

The server sends every change at once over a connection that stays open; nothing is polled. When the
connection is lost, the entities are *unavailable* and Home Assistant tries again after 2 seconds, then
less and less often, at most every half minute or so.

On a server that offers encryption, the connection is encrypted. Home Assistant notes the key of the server
at the pairing and accepts no other afterwards.

## Automation examples

Close all shutters of the living room at sunset:

```yaml
automation:
  - alias: "Living room: shutters at sunset"
    triggers:
      - trigger: sun
        event: sunset
    actions:
      - action: cover.close_cover
        target:
          area_id: living_room
```

Start the HyperVisu scenario "All off" when the last person leaves:

```yaml
automation:
  - alias: "Everybody has left"
    triggers:
      - trigger: numeric_state
        entity_id: zone.home
        below: 1
    actions:
      - action: scene.turn_on
        target:
          entity_id: scene.all_off
```

Voice: expose the entities under **Settings → Voice assistants → Expose**, then say for example
"turn on the dimmer in the living room". Rooms and names are those of HyperVisu.

## Known limitations

- The area of a device is only proposed when the device first appears. A device you move to another room in
  HyperVisu later keeps its area in Home Assistant; change it there.
- A shutter that does not report its position is shown as *unknown*. Opening, closing and stopping work.
- An alarm shows what its panel reports. Without a report, a command does not change the state shown.
- After a restart of the HyperVisu server, the devices come back by themselves after about a minute.
- Home Assistant calls partial arming *armed home*.
- Pausing and stopping music is the same command in HyperVisu.

## Troubleshooting

### The server is not discovered

**Cause**: discovery does not cross routers or separate networks (VLANs), and it needs the bridge to be on.

1. Switch on the Home Assistant bridge in the HyperVisu admin panel.
2. Choose **Add integration → HyperVisu** and enter the address of the server.

### "This HyperVisu server needs version 3.2.0 or later"

**Cause**: the server does not have the Home Assistant bridge, which exists since version 3.2.0. Update the
server from its admin panel.

### "This code is wrong or no longer valid"

**Cause**: a code works once and for 10 minutes. Ask for a new one. After several wrong codes, wait a minute.

### Some devices are missing

Open the Home Assistant bridge page in HyperVisu and choose **Not offered**: the page gives the reason for
each device.

### A device is unavailable

**Cause**: if only some devices are unavailable, HyperVisu has no connection to their protocol: look at the
device in HyperVisu. If all are, Home Assistant has no connection to the server: check that the server is on
and that its address has not changed.

### Home Assistant asks to pair again

**Cause**: this Home Assistant was unpaired in HyperVisu, or the server has another key, for example after
it was replaced or reset. If you did not expect this, check that the address belongs to your server before
you enter a new code.

### "… and this integration do not match"

**Cause**: the server and the integration are too far apart. Update both; the message goes away by itself.

### Asking for help

Download the diagnostics (menu of the integration → **Download diagnostics**) and add them to an
[issue](https://github.com/elausys/hypervisu-home-assistant-integration/issues). They contain no names, rooms, addresses or codes.

## Removing the integration

1. Open **Settings → Devices & services → HyperVisu**, then choose **Delete** in the menu.
2. In the HyperVisu admin panel, on the Home Assistant bridge page, choose **Unpair** beside this Home
   Assistant, so that its access ends too. Switch the bridge off if nothing else uses it.
3. To remove the files as well, remove the integration under **Settings → Marketplace** and restart Home
   Assistant.
