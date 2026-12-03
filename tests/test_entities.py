"""What the entities show and what they send to the device."""

from typing import Any

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.philips_air_local.const import CONF_REQUEST_STATUS
from lib.tests.fake_device import FakeDevice
from lib.tests.helpers import load_status, until

from .conftest import (
    HUMIDIFIER_HOST,
    HUMIDIFIER_ID,
    PURIFIER_HOST,
    PURIFIER_ID,
    entry_for,
    set_up,
)


def state(hass: HomeAssistant, entity_id: str) -> str:
    current = hass.states.get(entity_id)
    assert current is not None, entity_id
    return current.state


def attribute(hass: HomeAssistant, entity_id: str, name: str) -> Any:
    current = hass.states.get(entity_id)
    assert current is not None, entity_id
    return current.attributes.get(name)


async def call(
    hass: HomeAssistant, domain: str, service: str, entity_id: str, **data: Any
) -> None:
    await hass.services.async_call(
        domain, service, {ATTR_ENTITY_ID: entity_id, **data}, blocking=True
    )


async def test_purifier_sensors(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    assert state(hass, "sensor.test_pm2_5") == "1"
    # The unit its history was recorded in.
    assert attribute(hass, "sensor.test_pm2_5", "unit_of_measurement") == "μg/m³"
    assert state(hass, "sensor.test_allergen_index") == "1"
    assert state(hass, "sensor.test_gas_level") == "1"
    assert state(hass, "sensor.test_temperature") == "24.4"
    assert state(hass, "sensor.test_humidity") == "23"
    assert state(hass, "sensor.test_filter_life") == "58"  # 5515 of 9600 h
    assert state(hass, "sensor.test_filter_replacement_in") == "5515"
    assert state(hass, "sensor.test_pre_filter_cleaning") == "87"  # 622 of 720 h
    assert state(hass, "binary_sensor.test_filter") == "off"
    assert state(hass, "binary_sensor.test_pre_filter") == "off"
    assert hass.states.get("binary_sensor.test_water_tank") is None
    assert hass.states.get("binary_sensor.test_no_water_shutdown") is None
    assert hass.states.get("sensor.test_filter_cleaning") is None
    assert hass.states.get("binary_sensor.test_filter_cleaning") is None


async def test_diagnostics_are_shown_from_the_start(
    hass: HomeAssistant, purifier_entry: FakeDevice, entity_registry: er.EntityRegistry
) -> None:
    for entity_id in (
        "sensor.test_signal_strength",
        "sensor.test_last_restart",
        "sensor.test_error_code",
        "sensor.test_free_memory",
        "binary_sensor.test_unknown_error",
    ):
        entry = entity_registry.async_get(entity_id)
        assert entry is not None, entity_id
        assert entry.entity_category is EntityCategory.DIAGNOSTIC, entity_id
        assert entry.disabled_by is None, entity_id
    assert state(hass, "sensor.test_error_code") == "0"
    assert state(hass, "binary_sensor.test_unknown_error") == "off"


async def test_purifier_follows_the_device(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    fan = hass.states.get("fan.test")
    assert fan is not None
    assert fan.state == "on"
    assert fan.attributes["preset_mode"] == "auto"
    assert fan.attributes["preset_modes"] == ["auto", "sleep", "medium", "turbo"]
    assert fan.attributes["percentage"] is None

    purifier_entry.change(D0310C=3)
    await until(lambda: attribute(hass, "fan.test", "percentage") == 60)
    assert attribute(hass, "fan.test", "preset_mode") is None

    purifier_entry.change(D05207=720, D0520D=0)
    await until(lambda: state(hass, "binary_sensor.test_pre_filter") == "on")
    assert state(hass, "sensor.test_pre_filter_cleaning") == "0"


async def test_purifier_commands(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    await call(hass, "fan", "set_preset_mode", "fan.test", preset_mode="turbo")
    await call(hass, "fan", "set_percentage", "fan.test", percentage=20)
    await call(hass, "fan", "turn_on", "fan.test", percentage=100)
    await call(hass, "fan", "turn_on", "fan.test", preset_mode="sleep")
    await call(hass, "fan", "set_percentage", "fan.test", percentage=0)
    await call(hass, "fan", "turn_off", "fan.test")
    await until(lambda: state(hass, "fan.test") == "off")
    await call(hass, "fan", "set_preset_mode", "fan.test", preset_mode="auto")
    await call(hass, "switch", "turn_on", "switch.test_child_lock")
    await call(hass, "switch", "turn_off", "switch.test_beep")
    await call(hass, "switch", "turn_on", "switch.test_beep")
    await call(hass, "select", "select_option", "select.test_timer", option="3h")
    await call(
        hass, "select", "select_option", "select.test_display_brightness", option="dim"
    )
    await call(
        hass, "select", "select_option", "select.test_display_shows", option="gas"
    )
    sent = [
        {
            k: v
            for k, v in command.items()
            if not k.endswith("Id") and k != "CommandType"
        }
        for command in purifier_entry.commands
        if "otacheck" not in command and command
    ]
    assert sent == [
        # On already: the power would only cost a beep.
        {"D0310C": 18},
        {"D0310C": 1},
        {"D0310C": 5},
        {"D0310C": 17},
        {"D03102": 0},
        {"D03102": 0},
        {"D03102": 1, "D0310C": 0},  # off: switched on with the preset
        {"D03103": 1},
        {"D03130": 0},
        {"D03130": 100},
        {"D03110": 4},
        {"D03105": 115},
        {"D0312A": 2},
    ]


async def test_purifier_selects_and_switches_show_the_device(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    assert state(hass, "select.test_timer") == "off"
    assert state(hass, "select.test_display_brightness") == "off"
    assert state(hass, "select.test_light") == "off"
    assert state(hass, "select.test_display_shows") == "pm25"
    assert attribute(hass, "select.test_display_shows", "options") == ["pm25", "gas"]
    assert state(hass, "switch.test_child_lock") == "off"
    assert state(hass, "switch.test_beep") == "on"
    assert state(hass, "switch.test_auto_plus") == "on"
    assert state(hass, "switch.test_sensors_in_standby") == "on"
    assert hass.states.get("select.test_ambient_light") is None
    assert hass.states.get("switch.test_quickdry") is None


async def test_the_option_shown_is_not_written_again(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    # An AC4220 switches its preferred index at every write: writing PM2.5
    # while it shows PM2.5 would switch it to the gas level.
    await call(
        hass, "select", "select_option", "select.test_display_shows", option="pm25"
    )

    assert not any("D0312A" in command for command in purifier_entry.commands)


async def test_a_refused_command_is_an_error(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    purifier_entry.silent = True
    with pytest.raises(HomeAssistantError, match="did not take the command"):
        await call(hass, "fan", "turn_off", "fan.test")


async def test_purifier_filters_start_over(
    hass: HomeAssistant, purifier_entry: FakeDevice, entity_registry: er.EntityRegistry
) -> None:
    purifier_entry.change(D0520D=0, D0540E=40)
    await until(lambda: state(hass, "binary_sensor.test_pre_filter") == "on")
    assert hass.states.get("button.test_reset_filter_cleaning") is None
    entry = entity_registry.async_get("button.test_reset_filter")
    assert entry is not None
    assert entry.entity_category is EntityCategory.CONFIG

    await call(hass, "button", "press", "button.test_reset_pre_filter")
    await until(lambda: state(hass, "binary_sensor.test_pre_filter") == "off")
    await call(hass, "button", "press", "button.test_reset_filter")
    await until(lambda: state(hass, "sensor.test_filter_life") == "100")

    # Past the request for the status made on starting.
    assert purifier_entry.commands[-2:] == [{"D0520D": 720}, {"D0540E": 9600}]


async def test_humidifier_filter_cleaning_starts_over(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    assert hass.states.get("button.humidifier_reset_pre_filter") is None
    assert state(hass, "button.humidifier_reset_filter") == "unknown"

    await call(hass, "button", "press", "button.humidifier_reset_filter_cleaning")
    await until(lambda: state(hass, "sensor.humidifier_filter_cleaning") == "100")

    assert humidifier_entry.commands[-1] == {"D0520D": 360}


async def test_a_refused_reset_is_an_error(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    purifier_entry.silent = True
    with pytest.raises(HomeAssistantError, match="did not take the command"):
        await call(hass, "button", "press", "button.test_reset_filter")


async def test_humidifier_waits_for_water(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    humidifier = hass.states.get("humidifier.humidifier")
    assert humidifier is not None
    assert humidifier.state == "on"
    assert humidifier.attributes["action"] == "idle"  # the tank is empty
    assert humidifier.attributes["mode"] == "auto"
    assert humidifier.attributes["humidity"] == 50
    assert humidifier.attributes["current_humidity"] == 28
    assert state(hass, "binary_sensor.humidifier_water_tank") == "on"
    assert hass.states.get("fan.humidifier") is None
    assert hass.states.get("sensor.humidifier_pm2_5") is None

    humidifier_entry.change(D03240=0)
    await until(lambda: state(hass, "binary_sensor.humidifier_water_tank") == "off")
    humidifier = hass.states.get("humidifier.humidifier")
    assert humidifier is not None
    assert humidifier.attributes["action"] == "humidifying"


async def test_air_quality_and_fan_speed(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    assert state(hass, "sensor.test_air_quality") == "good"  # allergen index 1
    assert attribute(hass, "sensor.test_air_quality", "options") == [
        "good",
        "fair",
        "poor",
        "very_poor",
    ]
    assert state(hass, "sensor.test_fan_speed") == "1"

    # Speed 5 and turbo report the same step.
    purifier_entry.change(D03120=8, D0310D=18)
    await until(lambda: state(hass, "sensor.test_fan_speed") == "5")
    assert state(hass, "sensor.test_air_quality") == "poor"

    purifier_entry.change(D03102=0)
    await until(lambda: state(hass, "sensor.test_fan_speed") == "0")

    purifier_entry.change(D03102=1, D0310D=7)  # a step never seen
    await until(lambda: state(hass, "sensor.test_fan_speed") == "unknown")


async def test_humidifier_fan_speed_and_no_air_quality(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    assert state(hass, "sensor.humidifier_fan_speed") == "1"
    assert hass.states.get("sensor.humidifier_air_quality") is None

    humidifier_entry.change(D03240=-15360, D0310D=0)
    await until(lambda: state(hass, "sensor.humidifier_fan_speed") == "0")


async def test_humidifier_stops_when_not_assembled(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    # What the HU5710 sent with its cover off, and then back on.
    humidifier_entry.change(D03240=-15360)
    await until(lambda: state(hass, "binary_sensor.humidifier_assembly") == "on")
    assert state(hass, "binary_sensor.humidifier_water_tank") == "off"
    assert attribute(hass, "humidifier.humidifier", "action") == "idle"

    humidifier_entry.change(D03240=0)
    await until(lambda: state(hass, "binary_sensor.humidifier_assembly") == "off")
    assert attribute(hass, "humidifier.humidifier", "action") == "humidifying"


async def test_humidifier_stays_off_after_running_dry(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    shutdown = "binary_sensor.humidifier_no_water_shutdown"
    assert state(hass, shutdown) == "off"

    # What the HU5710 sent once it had switched itself off without water.
    humidifier_entry.change(D03240=-14080, D03102=0)
    await until(lambda: state(hass, shutdown) == "on")
    assert state(hass, "binary_sensor.humidifier_water_tank") == "on"
    assert state(hass, "binary_sensor.humidifier_unknown_error") == "off"
    assert attribute(hass, "humidifier.humidifier", "action") == "off"

    # Its tank lifted out and filled, then put back: water, but still off.
    humidifier_entry.change(D03240=-13312)
    await until(lambda: state(hass, "binary_sensor.humidifier_assembly") == "on")
    assert state(hass, "binary_sensor.humidifier_water_tank") == "off"
    assert state(hass, shutdown) == "on"
    humidifier_entry.change(D03240=-14336)
    await until(lambda: state(hass, "binary_sensor.humidifier_assembly") == "off")
    assert state(hass, shutdown) == "on"

    # Switched on again.
    humidifier_entry.change(D03240=0, D03102=1)
    await until(lambda: state(hass, shutdown) == "off")
    assert attribute(hass, "humidifier.humidifier", "action") == "humidifying"


async def test_humidifier_filter_reads_like_the_app(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    # One filter with two counters, which the Air+ app shows as 90 % and 12 %.
    assert state(hass, "sensor.humidifier_filter_cleaning") == "90"  # 323 of 360 h
    assert state(hass, "sensor.humidifier_filter_cleaning_in") == "323"
    assert state(hass, "sensor.humidifier_filter_life") == "12"  # 207 of 1800 h
    assert state(hass, "sensor.humidifier_filter_replacement_in") == "207"
    assert state(hass, "binary_sensor.humidifier_filter_cleaning") == "off"
    assert state(hass, "binary_sensor.humidifier_filter") == "off"
    for entity_id in (
        "sensor.humidifier_pre_filter_cleaning",
        "sensor.humidifier_pre_filter_cleaning_in",
        "binary_sensor.humidifier_pre_filter",
    ):
        assert hass.states.get(entity_id) is None, entity_id

    humidifier_entry.change(D0520D=0)
    await until(lambda: state(hass, "binary_sensor.humidifier_filter_cleaning") == "on")
    assert state(hass, "sensor.humidifier_filter_cleaning") == "0"


async def test_a_due_filter_is_no_unknown_error(
    hass: HomeAssistant, purifier_entry: FakeDevice, humidifier_entry: FakeDevice
) -> None:
    # What an AC4220 sent with its pre-filter's hours set to 0.
    purifier_entry.change(D03240=-16383, D0520D=0)
    await until(lambda: state(hass, "binary_sensor.test_pre_filter") == "on")
    assert state(hass, "binary_sensor.test_unknown_error") == "off"

    # What the HU5710 sent with an empty tank and its filter's replacement
    # hours set to 0.
    humidifier_entry.change(D03240=-16000, D0540E=0)
    await until(lambda: state(hass, "binary_sensor.humidifier_filter") == "on")
    assert state(hass, "binary_sensor.humidifier_unknown_error") == "off"
    assert attribute(hass, "humidifier.humidifier", "action") == "idle"

    # With water and only its filter due for cleaning, as an HU1508 sends,
    # it is not known to stop.
    humidifier_entry.change(D03240=-16352, D0520D=0, D0540E=207)
    await until(lambda: state(hass, "binary_sensor.humidifier_water_tank") == "off")
    assert state(hass, "binary_sensor.humidifier_filter_cleaning") == "on"
    assert state(hass, "binary_sensor.humidifier_unknown_error") == "off"
    assert attribute(hass, "humidifier.humidifier", "action") == "humidifying"


async def test_humidifier_ambient_light_reads_off_before_one_is_chosen(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    # The HU5710 was recorded with 0, as it reports while none is chosen.
    assert state(hass, "select.humidifier_ambient_light") == "off"
    assert attribute(hass, "select.humidifier_ambient_light", "options") == [
        "off",
        "warm",
        "dawn",
        "calm",
        "breath",
    ]


async def test_humidifier_commands(
    hass: HomeAssistant, humidifier_entry: FakeDevice
) -> None:
    # Home Assistant offers only the targets the device takes.
    assert attribute(hass, "humidifier.humidifier", "target_humidity_step") == 5

    await call(hass, "humidifier", "set_mode", "humidifier.humidifier", mode="high")
    await call(hass, "humidifier", "set_humidity", "humidifier.humidifier", humidity=57)
    await call(hass, "humidifier", "turn_off", "humidifier.humidifier")
    await call(hass, "humidifier", "turn_on", "humidifier.humidifier")
    await call(
        hass,
        "select",
        "select_option",
        "select.humidifier_ambient_light",
        option="dawn",
    )
    await call(hass, "switch", "turn_on", "switch.humidifier_quickdry")
    sent = [
        {
            k: v
            for k, v in command.items()
            if not k.endswith("Id") and k != "CommandType"
        }
        for command in humidifier_entry.commands
        if "otacheck" not in command and command
    ]
    assert sent == [
        {"D0310C": 65},
        {"D03128": 55},  # it switches to auto by itself
        {"D03102": 0},
        {"D03102": 1},
        {"D03137": 2},
        {"D03139": 1},
    ]


async def test_entities_wait_for_the_first_status(
    hass: HomeAssistant, humidifier: FakeDevice, unload_all: None
) -> None:
    await set_up(
        hass, entry_for(HUMIDIFIER_HOST, HUMIDIFIER_ID, **{CONF_REQUEST_STATUS: False})
    )
    assert hass.states.get("humidifier.humidifier") is None
    assert state(hass, "button.humidifier_request_status") == "unknown"

    await call(hass, "button", "press", "button.humidifier_request_status")
    await until(lambda: hass.states.get("humidifier.humidifier") is not None)
    assert state(hass, "sensor.humidifier_filter_life") == "12"  # 207 of 1800 h


async def test_entities_go_unavailable_with_the_device(
    hass: HomeAssistant, purifier_entry: FakeDevice
) -> None:
    purifier_entry.silent = True
    await until(lambda: state(hass, "fan.test") == STATE_UNAVAILABLE, seconds=5)
    assert state(hass, "button.test_request_status") == STATE_UNAVAILABLE

    purifier_entry.silent = False
    await until(lambda: state(hass, "fan.test") == "on", seconds=5)


async def _humidifier_from(
    hass: HomeAssistant, network: dict[str, FakeDevice], fixture: str
) -> FakeDevice:
    """A humidifier described from someone else's report, set up."""
    status = load_status(fixture)
    fake = await FakeDevice.start(
        status,
        info={
            "product_id": status["ProductId"],
            "device_id": HUMIDIFIER_ID,
            "name": "Test",
            "type": status["D01S04"],
            "modelid": status["D01S05"],
            "swversion": "0.0.0",
            "option": "119",
        },
    )
    network[HUMIDIFIER_HOST] = fake
    await set_up(hass, entry_for(HUMIDIFIER_HOST, HUMIDIFIER_ID))
    await until(lambda: hass.states.get("humidifier.test") is not None)
    return fake


def _settings(fake: FakeDevice) -> list[dict[str, Any]]:
    return [
        {
            k: v
            for k, v in command.items()
            if not k.endswith("Id") and k != "CommandType"
        }
        for command in fake.commands
        if "otacheck" not in command and command
    ]


async def test_hu4209_from_its_owners_statuses(
    hass: HomeAssistant, network: dict[str, FakeDevice], unload_all: None
) -> None:
    fake = await _humidifier_from(hass, network, "hu4209_00.json")

    assert attribute(hass, "humidifier.test", "min_humidity") == 40
    assert attribute(hass, "humidifier.test", "max_humidity") == 70
    assert state(hass, "sensor.test_fan_speed") == "3"  # high
    assert state(hass, "sensor.test_filter_life") == "100"
    for entity_id in ("select.test_ambient_light", "switch.test_child_lock"):
        assert hass.states.get(entity_id) is None, entity_id

    await call(hass, "switch", "turn_on", "switch.test_beep")
    await call(hass, "humidifier", "set_humidity", "humidifier.test", humidity=64)
    await until(lambda: attribute(hass, "humidifier.test", "mode") == "auto")
    await call(hass, "humidifier", "set_humidity", "humidifier.test", humidity=47)

    assert _settings(fake) == [
        {"D03130": 100},
        {"D03128": 60, "D0310C": 0},  # not seen to switch to auto by itself
        {"D03128": 50},  # in auto already
    ]


async def test_hu1509_from_an_owners_status(
    hass: HomeAssistant, network: dict[str, FakeDevice], unload_all: None
) -> None:
    await _humidifier_from(hass, network, "hu1509_00.json")

    assert attribute(hass, "humidifier.test", "available_modes") == [
        "auto",
        "sleep",
        "medium",
        "high",
    ]
    assert state(hass, "sensor.test_filter_cleaning") == "87"  # 156 of 180 h
    assert state(hass, "select.test_ambient_light") == "off"
    for entity_id in (
        "sensor.test_fan_speed",  # which step each mode reports is not known
        "sensor.test_filter_life",  # it counts down to cleaning only
        "switch.test_child_lock",
        "switch.test_quickdry",
    ):
        assert hass.states.get(entity_id) is None, entity_id


async def _purifier_from(
    hass: HomeAssistant, network: dict[str, FakeDevice], fixture: str
) -> FakeDevice:
    """A purifier described from someone else's report, set up."""
    status = load_status(fixture)
    fake = await FakeDevice.start(
        status,
        info={
            "product_id": status["ProductId"],
            "device_id": PURIFIER_ID,
            "name": "Test",
            "type": status["D01S04"],
            "modelid": status["D01S05"],
            "swversion": "0.0.0",
            "option": "119",
        },
    )
    network[PURIFIER_HOST] = fake
    await set_up(hass, entry_for(PURIFIER_HOST, PURIFIER_ID))
    await until(lambda: hass.states.get("fan.test") is not None)
    return fake


async def test_ac2210_from_its_owners_statuses(
    hass: HomeAssistant, network: dict[str, FakeDevice], unload_all: None
) -> None:
    fake = await _purifier_from(hass, network, "ac2210_10.json")

    assert attribute(hass, "fan.test", "percentage_step") == 20
    assert state(hass, "select.test_ambient_light") == "calm"
    # 18,487 of 19,200 h and 29 of 720 h: its owner's Air+ app showed 97 and 5 %.
    assert state(hass, "sensor.test_filter_life") == "97"
    assert state(hass, "sensor.test_pre_filter_cleaning") == "5"
    assert hass.states.get("select.test_display_shows") is None

    await call(
        hass, "select", "select_option", "select.test_ambient_light", option="breath"
    )

    assert _settings(fake) == [{"D03137": 4}]


async def test_ac0950_from_its_owners_statuses(
    hass: HomeAssistant, network: dict[str, FakeDevice], unload_all: None
) -> None:
    fake = await _purifier_from(hass, network, "ac0951_13.json")

    assert attribute(hass, "fan.test", "preset_modes") == [
        "auto",
        "sleep",
        "medium",
        "turbo",
    ]
    assert attribute(hass, "fan.test", "percentage_step") is None  # no speeds
    assert state(hass, "sensor.test_fan_speed") == "2"
    assert attribute(hass, "select.test_display_brightness", "options") == [
        "off",
        "dim",
        "bright",
    ]
    for entity_id in (
        "select.test_light",
        "select.test_display_shows",
        "switch.test_auto_plus",
    ):
        assert hass.states.get(entity_id) is None, entity_id

    await call(hass, "switch", "turn_off", "switch.test_beep")

    assert _settings(fake) == [{"D03130": 0}]
