"""Every translation says everything strings.json says, with the same placeholders."""

import json
from pathlib import Path
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.generated.languages import LANGUAGES
from homeassistant.helpers.translation import async_get_translations
import pytest

from lib.tests.fake_device import FakeDevice
from lib.tests.helpers import until

from .conftest import PURIFIER_HOST, PURIFIER_ID, entry_for, set_up

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "philips_air_local"
STRINGS = json.loads((INTEGRATION / "strings.json").read_text())
FILES = sorted((INTEGRATION / "translations").glob("*.json"))
PLACEHOLDER = re.compile(r"\{\w+\}")


def flatten(tree: dict[str, Any], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in tree.items():
        if isinstance(value, dict):
            flat |= flatten(value, f"{prefix}{key}.")
        else:
            flat[f"{prefix}{key}"] = value
    return flat


def test_english_is_strings() -> None:
    english = json.loads((INTEGRATION / "translations" / "en.json").read_text())
    assert english == STRINGS


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_translation_is_complete(path: Path) -> None:
    assert path.stem in LANGUAGES
    expected = flatten(STRINGS)
    translated = flatten(json.loads(path.read_text()))
    assert translated.keys() == expected.keys()
    for key, text in translated.items():
        assert text.strip(), key
        assert sorted(PLACEHOLDER.findall(text)) == sorted(
            PLACEHOLDER.findall(expected[key])
        ), key


def test_the_dashboard_speaks_every_language_too() -> None:
    dashboard = json.loads(
        (INTEGRATION.parent.parent / "frontend/src/translations.json").read_text()
    )
    assert sorted(dashboard) == sorted(path.stem for path in FILES)
    for language, texts in dashboard.items():
        assert texts.keys() == dashboard["en"].keys(), language


async def test_entity_names_follow_the_language(
    hass: HomeAssistant, purifier: FakeDevice, unload_all: None
) -> None:
    hass.config.language = "pl"
    names = await async_get_translations(hass, "pl", "entity", ["philips_air_local"])
    assert (
        names["component.philips_air_local.entity.sensor.filter_life.name"]
        == "Żywotność filtra"
    )

    await set_up(hass, entry_for(PURIFIER_HOST, PURIFIER_ID))
    await until(lambda: hass.states.get("sensor.test_zywotnosc_filtra") is not None)
    state = hass.states.get("binary_sensor.test_filtr")
    assert state is not None
    assert state.attributes["friendly_name"] == "Test Filtr"
