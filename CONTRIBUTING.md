# Contributing

Thanks for helping. Bugs and new devices are welcome as issues; code as
pull requests against `main`.

## Setup

Install [mise](https://mise.jdx.dev), then:

```sh
mise install       # uv, pnpm and Node, at the versions this repository uses
mise run setup     # dependencies, the dashboard's bundle and git hooks
mise run check     # lint and tests, as CI runs them
```

`mise tasks` lists everything else. Without mise, `uv sync`,
`pnpm --dir frontend install`, `pnpm --dir frontend run build` and
`uv run pre-commit install` do the same.

## Layout

| Path | What it is |
| --- | --- |
| `lib/src/aiophilipsair` | The protocol library, published to PyPI |
| `lib/tests/fixtures/status` | Statuses recorded from real devices, one per model |
| `custom_components/philips_air_local` | The Home Assistant integration |
| `tests` | The integration's tests |
| `frontend` | The dashboard strategy, in TypeScript, bundled into the integration's `www/` |

The library knows nothing about Home Assistant; the integration talks to
devices only through it.

## Adding a device

A model is described by what its status means. Start from a recorded
status, put it in `lib/tests/fixtures/status/<model>.json` (for example
`ac3420_10.json`) and **anonymize it first**: `DeviceId`, the serial
number `D01S0D` and the device name `D01S03` must not be the real ones.

## Texts and translations

The English texts live in `custom_components/philips_air_local/strings.json`,
and `translations/en.json` is an exact copy of it. Every other file in
`translations/` has the same keys and placeholders: `tests/test_translations.py`
checks it. A new or changed text is changed in every language in the same
pull request; if you cannot translate it, say so in the pull request rather
than leaving English in another language's file.

The dashboard's texts live in `frontend/src/translations.json`, in the same
languages; the integration's test and the dashboard's own check that none
is missing.

## Trying it in Home Assistant

`mise run dev` starts Home Assistant at <http://localhost:8123> with the
integration and the library from this repository. Its configuration lives
in `.devhome/`, which git ignores. `mise run watch` rebuilds the dashboard
on every change; reload the page to see it.

## Commits and pull requests

- One topic per pull request; CI must pass.
- Commit messages say what changes for the user, in English.
- User-facing text comes in English and Polish.
