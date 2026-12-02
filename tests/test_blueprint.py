"""The notification blueprint, run by Home Assistant's own automations."""

from pathlib import Path
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.blueprint.models import DomainBlueprints
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from lib.tests.fake_device import FakeDevice
from lib.tests.helpers import until

BLUEPRINTS = Path(__file__).parents[1] / "blueprints"
WATER_TANK = "binary_sensor.humidifier_water_tank"
ASSEMBLY = "binary_sensor.humidifier_assembly"
COVER_OFF = -15360  # what the HU5710 sent with its cover off


@pytest.fixture(autouse=True)
def _blueprints_of_this_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        DomainBlueprints,
        "blueprint_folder",
        property(lambda blueprints: BLUEPRINTS / blueprints.domain),
    )


async def use_blueprint(hass: HomeAssistant, **inputs: Any) -> list[ServiceCall]:
    """Watch the humidifier's problems; return the calls of the extra action."""
    calls: list[ServiceCall] = async_mock_service(hass, "test", "notify")
    assert await async_setup_component(hass, "persistent_notification", {})
    config = {
        "use_blueprint": {
            "path": "philips_air_local/problems.yaml",
            "input": {
                "problems": [WATER_TANK, ASSEMBLY],
                "actions": [
                    {
                        "action": "test.notify",
                        "data": {
                            "title": "{{ title }}",
                            "message": "{{ message }}",
                            "solved": "{{ solved }}",
                        },
                    }
                ],
                **inputs,
            },
        }
    }
    assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()
    return calls


def told(calls: list[ServiceCall]) -> list[tuple[str, str, bool]]:
    return sorted((c.data["title"], c.data["message"], c.data["solved"]) for c in calls)


def notifications(hass: HomeAssistant) -> dict[str, tuple[str | None, str]]:
    shown = persistent_notification._async_get_or_create_notifications(hass)
    return {key: (note["title"], note["message"]) for key, note in shown.items()}


async def test_told_when_a_problem_starts_and_when_it_is_solved(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    calls = await use_blueprint(hass, delay={"seconds": 0}, when_solved=True)

    # The tank was empty from the start; now it is full and the cover off.
    humidifier_entry.change(D03240=COVER_OFF)
    await until(lambda: len(calls) == 2)
    assert told(calls) == [
        ("Humidifier", "Assembly: Incomplete", False),
        ("Humidifier", "Water tank: OK", True),
    ]
    assert notifications(hass) == {
        f"philips_air_local_{ASSEMBLY}": ("Humidifier", "Assembly: Incomplete")
    }

    humidifier_entry.change(D03240=0)
    await until(lambda: len(calls) == 3)
    assert told(calls[2:]) == [("Humidifier", "Assembly: OK", True)]
    assert notifications(hass) == {}


async def test_a_short_problem_says_nothing(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    calls = await use_blueprint(hass, when_solved=True)  # a minute by default

    humidifier_entry.change(D03240=COVER_OFF)
    await until(lambda: hass.states.get(ASSEMBLY).state == "on")  # type: ignore[union-attr]
    humidifier_entry.change(D03240=0)
    await until(lambda: hass.states.get(ASSEMBLY).state == "off")  # type: ignore[union-attr]
    await hass.async_block_till_done()

    assert calls == []
    assert notifications(hass) == {}


async def test_only_the_extra_actions(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    calls = await use_blueprint(hass, delay={"seconds": 0}, in_home_assistant=False)

    humidifier_entry.change(D03240=COVER_OFF)
    await until(lambda: len(calls) == 1)
    await hass.async_block_till_done()

    # Not when solved, which is off by default.
    assert told(calls) == [("Humidifier", "Assembly: Incomplete", False)]
    assert notifications(hass) == {}
