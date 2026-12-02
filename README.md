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
  not fully assembled, …), not one opaque code.
- **Firmware:** the installed version as an update entity.
- **Notifications:** a blueprint that tells you, in Home Assistant and on
  your phone, when a filter, the water or an error needs attention.
- **Diagnostics:** the raw status of the device, with identifiers redacted,
  which is also all it takes to add a new model.
- **Languages:** English and 40 other European languages, from Albanian
  to Welsh.

## Devices

Tested on real hardware:

| Model | Kind | Firmware |
| --- | --- | --- |
| AC4220/12 | air purifier | 0.2.3 |
| HU5710/00 | humidifier | 0.4.7 |

Home Assistant finds these on your network by the MAC prefix of their
Wi-Fi module (C8:93:46 and D0:BA:E4, both MXCHIP) and asks before adding
them; any other device is added by its address.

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

## Trademarks

Philips is a trademark of Koninklijke Philips N.V. This project is not
affiliated with or endorsed by Philips or Versuni.

## License

[MIT](LICENSE)
