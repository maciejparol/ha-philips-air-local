<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/philips_air_local/brand/dark_logo@2x.png">
    <img alt="Air Local" src="custom_components/philips_air_local/brand/logo@2x.png" height="96">
  </picture>
</p>

# Philips Air Local

[Polski](README.pl.md)

A Home Assistant integration for Philips air purifiers and humidifiers of
the "Air+" generation. It talks to each device directly on your network,
with no cloud account, and aims to expose everything the device reports:
not only its modes, but its filters, its errors and its firmware.

> **Status:** under development. Nothing is released yet.

## What it will do

- **Control:** power, modes and fan speeds, target humidity, lights,
  timers, child lock, beeps and every other setting the device accepts.
- **Air:** PM2.5, allergen and gas indices, humidity, temperature, and air
  quality as good, fair, poor or very poor (Philips' scale of the allergen
  index). The speed the fan actually runs at, whatever the mode.
- **Filters:** hours left and percentage for each filter, a problem sensor
  when one needs cleaning or replacing, and a button to reset its counter.
  Resetting a filter resets its cleaning counter too, as a new filter is
  clean; the devices do so themselves.
- **Errors:** every error bit as its own sensor (water tank empty, device
  not fully assembled, switched off for lack of water, …), not one opaque
  code.
- **Firmware:** the installed version as an update entity.
- **Notifications:** a blueprint that tells you, in Home Assistant and on
  your phone, when a filter, the water or an error needs attention.
- **Diagnostics:** the raw status of the device, with identifiers redacted,
  which is also all it takes to add a new model.
- **Languages:** English and 40 other European languages, from Albanian
  to Welsh.

## Dashboard

**Settings → Dashboards → Add dashboard → Philips Air Local** adds a
dashboard that builds itself from your devices. With two or more, an
**Overview** comes first: each device with its controls, gauges and
filters, its heading leading to its page. Then each device has a page of
its own, headed by its name, area and model:

- **Controls:** a purifier's fan speeds and presets, or a humidifier's
  target humidity and modes, with the speed the fan really runs at, the
  timer and the problems that stop the device.
- **Air:** what the device is for on a gauge, then each measurement with
  its trend and the last day in a graph. A purifier's PM2.5 and allergen
  index are coloured like its light ring, from blue to red (PM2.5 on the
  12/35/55 µg/m³ scale of Philips' European manuals); a humidifier's
  humidity goes from too dry to too damp, green from 40 to 60 %.
- **Filters:** how much of each filter is left, whether one is due, and
  a button to reset its counter once you clean or replace it. It asks
  first: the count it replaces is gone.
- **Settings** and **Diagnostics:** every setting the device has, and its
  signal, restarts, error code, model and firmware. The Diagnostics heading
  opens the device's page, with its diagnostics file.

A problem shows on top of the page while it lasts. A device added later
gets its page by itself. Identical devices that share a name are told
apart by their area, as in "Purifier · Bedroom", and where they share
that too, by a number in the order they were added; renaming one in
Home Assistant renames its page. In the dashboard's raw configuration
you can choose the devices and their order, or leave the overview or the
diagnostics out:

```yaml
strategy:
  type: custom:philips-air-local
  devices: [<device id>, <device id>]
  overview: false
  diagnostics: false
```

## Notifications

[![Import the blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fmaciejparol%2Fha-philips-air-local%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fphilips_air_local%2Fproblems.yaml)

The [problems blueprint](blueprints/automation/philips_air_local/problems.yaml)
tells you when a filter needs cleaning or replacing, the water tank is
empty, the device is not fully assembled, a humidifier switched itself off
for lack of water and waits to be switched on again, or the device reports
an error not known yet. Each problem waits among Home Assistant's notifications until it is
solved; add actions of your own to hear about it on your phone too. The
message is the sensor's name and state in your Home Assistant's language,
such as "Water tank: Empty".

## Devices

Tested on real hardware:

| Model | Kind | Firmware |
| --- | --- | --- |
| AC4220/12 | air purifier | 0.2.3 |
| HU5710/00 | humidifier | 0.4.7 |

Described from the statuses their owners shared, not tested here; their
diagnostics say `"verified": false`, and word that one works, or does not,
is welcome:

| Model | Kind | Firmware | Same as | Source |
| --- | --- | --- | --- | --- |
| AC0950/80, AC0951/13 | air purifier | 0.3.3 | | kongo09/philips-airpurifier-coap [#158](https://github.com/kongo09/philips-airpurifier-coap/issues/158), [#163](https://github.com/kongo09/philips-airpurifier-coap/issues/163), [#230](https://github.com/kongo09/philips-airpurifier-coap/issues/230) |
| AC2210/10, AC2220/10, AC2221/13 | air purifier | 0.2.1, 0.2.3 | | kongo09/philips-airpurifier-coap [#288](https://github.com/kongo09/philips-airpurifier-coap/issues/288), [#306](https://github.com/kongo09/philips-airpurifier-coap/issues/306), [#307](https://github.com/kongo09/philips-airpurifier-coap/issues/307), [#345](https://github.com/kongo09/philips-airpurifier-coap/issues/345), tinkerologie/ha-philips-airpurifier [#26](https://github.com/tinkerologie/ha-philips-airpurifier/issues/26), [#58](https://github.com/tinkerologie/ha-philips-airpurifier/issues/58) |
| AC3220/10 | air purifier | 0.1.9 | AC4220, without gas sensor | kongo09/philips-airpurifier-coap [#181](https://github.com/kongo09/philips-airpurifier-coap/issues/181) |
| AC4221/11 | air purifier | 0.1.9, 0.2.3 | AC4220 | kongo09/philips-airpurifier-coap [#160](https://github.com/kongo09/philips-airpurifier-coap/issues/160), [#416](https://github.com/kongo09/philips-airpurifier-coap/issues/416) |
| HU1509/00, HU1510 | humidifier | 0.3.9 | | kongo09/philips-airpurifier-coap [#200](https://github.com/kongo09/philips-airpurifier-coap/issues/200), [homebridge-philips-airplus](https://github.com/kerdofficial/homebridge-philips-airplus) |
| HU4209/00 | humidifier | 0.7.1, 0.7.7 | | kongo09/philips-airpurifier-coap [#353](https://github.com/kongo09/philips-airpurifier-coap/issues/353), tinkerologie/ha-philips-airpurifier [#62](https://github.com/tinkerologie/ha-philips-airpurifier/issues/62) |

Home Assistant finds these devices on your network by their Wi-Fi
module, made by MXCHIP (by any of its MAC prefixes, or a host name starting
with `mxchip`), and asks before adding them; any other device is added by
its address. Once it has seen a device on the network, it finds it again by
its MAC address at a new IP address, however the device was added.

Other devices of the same generation (their Wi-Fi version starts with
`AWS_Philips_AIR`, and their status uses keys such as `D03102`) are added
from their diagnostics: open a **New device** issue.

A device serves only a few local connections at once: an AC4220 three,
and a place frees itself only minutes after a connection ends. When one
answers but sends no status, **Settings → Repairs** says so; close the
other integrations, apps or Home Assistant instances that reach it on the
local network, such as an older Philips integration.

## Repository

- [`custom_components/philips_air_local`](custom_components/philips_air_local)
  is the integration.
- [`lib`](lib) is [aiophilipsair](lib/README.md), the asyncio library that
  speaks the protocol. It is published to PyPI on its own.
- [`frontend`](frontend) is the dashboard, in TypeScript; the integration
  serves its bundle.

## Trademarks

Philips is a trademark of Koninklijke Philips N.V. This project is not
affiliated with or endorsed by Philips or Versuni.

## License

[MIT](LICENSE)
