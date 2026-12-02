# Security policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Please do not open a public issue. Report it privately through
[the vulnerability report form](https://github.com/maciejparol/ha-philips-air-local/security/advisories/new)
(**Security → Report a vulnerability**), with the steps to reproduce it and
the impact you see.

- You will get an answer within 7 days.
- A confirmed vulnerability is fixed, or mitigated, within 30 days.
- The advisory is published together with the fix, crediting you unless you
  prefer otherwise.

## What the integration does on your network

It talks only to the devices you add, over CoAP (UDP port 5683) on your
local network. It sends nothing to the internet and needs no account.

The devices encrypt their payloads with a key derived from a fixed secret
that is the same in every device. That keeps casual listeners out, but it
is not real security: anyone on the same network can read and control
these devices, with or without this integration. Keep them on a network you
trust, ideally an isolated one for smart-home devices.

Diagnostics redact the device id, serial number, name and MAC address.
