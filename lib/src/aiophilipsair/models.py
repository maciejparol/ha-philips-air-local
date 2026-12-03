"""What each model can do, and the values its settings take.

Every value here was seen on a real device. Values that were read off the
device but never written to it are marked as such in the comments; a
model with ``verified=False`` was described from someone else's report.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType

from .const import Key


class DeviceKind(StrEnum):
    """What a device is for."""

    PURIFIER = "purifier"
    HUMIDIFIER = "humidifier"


def _frozen(values: Mapping[str, int]) -> Mapping[str, int]:
    return MappingProxyType(dict(values))


# Timer: 0 is off, then one value per hour from 1 h (2) to 12 h (13).
TIMER_HOURS: Mapping[int, int] = MappingProxyType(
    {0: 0} | {hours: hours + 1 for hours in range(1, 13)}
)


@dataclass(frozen=True, kw_only=True, slots=True)
class ModelProfile:
    """The capabilities of one model and how its settings are written."""

    kind: DeviceKind
    # Key.MODE values of the presets, by preset name.
    modes: Mapping[str, int]
    # Key.MODE values of the manual fan speeds, slowest first.
    speeds: tuple[int, ...] = ()
    # Key.DISPLAY_BACKLIGHT values, by level name; "off" is always 0.
    backlight: Mapping[str, int] = field(default_factory=dict)
    # Key.LAMP_MODE values, by mode name.
    lamp_modes: Mapping[str, int] = field(default_factory=dict)
    # Key.AMBIENT_LIGHT_MODE values, by mode name.
    ambient_light_modes: Mapping[str, int] = field(default_factory=dict)
    # Key.PREFERRED_INDEX values: what the display and the auto mode follow.
    preferred_indices: Mapping[str, int] = field(default_factory=dict)
    # On/off settings the model has, with the value that means "on".
    switches: Mapping[Key, int] = field(default_factory=dict)
    # Key.FAN_STEP values the device reports, as the speed they stand for:
    # 0 is standing still, 1 the slowest.
    fan_steps: Mapping[int, int] = field(default_factory=dict)
    timer: bool = True
    humidity_range: tuple[int, int, int] | None = None  # min, max, step
    # The mode that keeps a target humidity of its own: setting a target
    # switches the device to it.
    target_humidity_mode: str | None = None
    # Whether the device was seen to switch to that mode by itself when a
    # target is set, so that the target can go alone.
    target_sets_mode: bool = False
    verified: bool = True

    def fan_speed(self, step: int | None) -> int | None:
        """The speed a reported Key.FAN_STEP stands for, or None if unknown."""
        return None if step is None else self.fan_steps.get(step)


AC4220 = ModelProfile(
    kind=DeviceKind.PURIFIER,
    modes=_frozen({"auto": 0, "sleep": 17, "medium": 19, "turbo": 18}),
    speeds=(1, 2, 3, 4, 5),
    # Read off the device: speeds 1-4 report themselves, speed 5 and turbo
    # both report 18; sleep runs at 1 and medium at 3.
    fan_steps=MappingProxyType({0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 18: 5}),
    backlight=_frozen({"off": 0, "auto": 101, "dim": 115, "bright": 123}),
    lamp_modes=_frozen({"off": 0, "air_quality": 1, "ambient": 2}),
    # Read off the device: it shows PM2.5 for 1 and the gas level for 2. Any
    # value written switches from one to the other, as its button does, so
    # it never shows the allergen index there and 0 is no choice.
    preferred_indices=_frozen({"pm25": 1, "gas": 2}),
    switches=MappingProxyType(
        {
            Key.CHILD_LOCK: 1,
            Key.BEEP: 100,
            Key.AUTO_PLUS: 1,
            Key.STANDBY_SENSORS: 1,
        }
    ),
)

# The AC4220 in another colour, as its owners say. Their AC4221/11 statuses,
# from firmware 0.1.9 and 0.2.3, have the AC4220's codename (Unicorn), keys,
# filter hours and values: the same modes and fan steps, speed 5 and turbo
# both 18, brightness 101, 123, 115 and 0. See
# github.com/kongo09/philips-airpurifier-coap/issues/160 and /issues/416.
AC4221 = replace(AC4220, verified=False)

# From an owner's status (kongo09/philips-airpurifier-coap issue 181: an
# AC3220/10, firmware 0.1.9), who calls it a smaller AC4220 without the
# gas sensor: its codename (Unicorn), keys and filter hours are the
# AC4220's. With no gas level to switch to, what its preferred index
# takes is not known, so it is not offered.
AC3220 = replace(AC4220, preferred_indices=_frozen({}), verified=False)

# From owners' statuses (kongo09/philips-airpurifier-coap issues 288, 306,
# 307 and 345, tinkerologie/ha-philips-airpurifier issues 26 and 58: an
# AC2210/10, an AC2220/10 and AC2221/13s, firmware 0.2.1 and 0.2.3), those
# of issue 306 each taken after changing one setting in the Air+ app. Its
# codename is Cobra. Its modes, speeds, fan steps, brightness and lamp are
# the AC4220's; it adds the ambient light's four scenes, has no gas sensor,
# and its filter lasts 19,200 h. Its preferred index read 1 throughout, so
# what else it takes is not known and it is not offered.
AC2210 = replace(
    AC4220,
    ambient_light_modes=_frozen({"warm": 1, "dawn": 2, "calm": 3, "breath": 4}),
    preferred_indices=_frozen({}),
    verified=False,
)

# From owners' statuses (kongo09/philips-airpurifier-coap issues 158, 163
# and 230: an AC0950/80 and an AC0951/13, firmware 0.3.3), most taken after
# changing one setting in the Air+ app. Its codename (Unicorn) and filter
# hours are the AC4220's, but it has no manual speeds, lamp, automatic
# brightness or Auto+. Its preferred index read 0 whichever index the app
# showed, so it is not offered.
AC0950 = ModelProfile(
    kind=DeviceKind.PURIFIER,
    modes=_frozen({"auto": 0, "sleep": 17, "medium": 19, "turbo": 18}),
    # Sleep reported 1, medium 2 and turbo 18; auto 1 or 2.
    fan_steps=MappingProxyType({0: 0, 1: 1, 2: 2, 18: 3}),
    backlight=_frozen({"off": 0, "dim": 115, "bright": 123}),
    switches=MappingProxyType(
        {Key.CHILD_LOCK: 1, Key.BEEP: 100, Key.STANDBY_SENSORS: 1}
    ),
    verified=False,
)

HU5710 = ModelProfile(
    kind=DeviceKind.HUMIDIFIER,
    modes=_frozen({"auto": 0, "sleep": 17, "medium": 19, "high": 65}),
    # Read off the device: sleep runs at 1, medium at 2, high at 3, auto at
    # what it chooses (3 well below its target); 0 with the cover off.
    fan_steps=MappingProxyType({0: 0, 1: 1, 2: 2, 3: 3}),
    # Read off the device, not written yet.
    backlight=_frozen({"off": 0, "dim": 115, "bright": 123}),
    lamp_modes=_frozen({"off": 0, "humidity": 1, "ambient": 2}),
    # 0 when no ambient light was chosen yet, as read; it is written too.
    ambient_light_modes=_frozen(
        {"off": 0, "warm": 1, "dawn": 2, "calm": 3, "breath": 4}
    ),
    switches=MappingProxyType(
        {
            Key.CHILD_LOCK: 1,
            Key.BEEP: 1,
            Key.STANDBY_SENSORS: 1,
            Key.AUTO_QUICKDRY: 1,
            Key.QUICKDRY: 1,
        }
    ),
    humidity_range=(30, 70, 5),
    # Measured: only auto keeps a target of its own, and setting a target in
    # sleep, medium or high switches the device to auto. Those three report
    # 70 %, the most it humidifies to, whatever auto's target is.
    target_humidity_mode="auto",
    # So the target goes alone: it beeps once for every setting a command
    # carries, changed or not, and twice for a target sent with auto.
    target_sets_mode=True,
)

# From an owner's status (kongo09/philips-airpurifier-coap issue 200,
# firmware 0.3.9), and from the values homebridge-philips-airplus writes
# to an HU1509 or HU1510: the modes, targets of 40 to 70 % in steps of 10,
# brightness, lamp, ambient scenes, beep and sensors in standby. An HU1510
# reports itself as HU1509/00. It has the HU5710's codename (Stargazer),
# but no child lock, no QuickDry and only a cleaning countdown, of 180 h.
# Which fan step each mode reports is not known, so its speed is not shown.
HU1509 = ModelProfile(
    kind=DeviceKind.HUMIDIFIER,
    modes=_frozen({"auto": 0, "sleep": 17, "medium": 19, "high": 65}),
    backlight=_frozen({"off": 0, "dim": 115, "bright": 123}),
    lamp_modes=_frozen({"off": 0, "humidity": 1, "ambient": 2}),
    ambient_light_modes=_frozen(
        {"off": 0, "warm": 1, "dawn": 2, "calm": 3, "breath": 4}
    ),
    switches=MappingProxyType({Key.BEEP: 1, Key.STANDBY_SENSORS: 1}),
    humidity_range=(40, 70, 10),
    target_humidity_mode="auto",
    verified=False,
)

# From two owners' statuses: kongo09/philips-airpurifier-coap issue 353
# (firmware 0.7.1) and tinkerologie/ha-philips-airpurifier issue 62
# (0.7.7), the latter with each mode and the targets 40, 50, 60 and 70 %
# set in the Air+ app. Its codename is Marigold. It has no ambient light,
# child lock or QuickDry, and like a purifier it beeps at 100. Brightness
# and lamp were seen only at 123 and 1; their other values are the HU5710's.
HU4209 = ModelProfile(
    kind=DeviceKind.HUMIDIFIER,
    modes=_frozen({"auto": 0, "sleep": 17, "medium": 19, "high": 65}),
    # Sleep reported 1, medium 2 and high 3; auto 0 at its target.
    fan_steps=MappingProxyType({0: 0, 1: 1, 2: 2, 3: 3}),
    backlight=_frozen({"off": 0, "dim": 115, "bright": 123}),
    lamp_modes=_frozen({"off": 0, "humidity": 1}),
    switches=MappingProxyType({Key.BEEP: 100, Key.STANDBY_SENSORS: 1}),
    humidity_range=(40, 70, 10),
    target_humidity_mode="auto",
    verified=False,
)

# By model, without the regional suffix after the slash.
PROFILES: Mapping[str, ModelProfile] = MappingProxyType(
    {
        "AC0950": AC0950,
        "AC0951": AC0950,
        "AC2210": AC2210,
        "AC2220": AC2210,
        "AC2221": AC2210,
        "AC3220": AC3220,
        "AC4220": AC4220,
        "AC4221": AC4221,
        "HU1509": HU1509,
        "HU1510": HU1509,  # should one report itself as such
        "HU4209": HU4209,
        "HU5710": HU5710,
    }
)


def profile_for(model: str | None) -> ModelProfile | None:
    """Return the profile of a model such as "AC4220/12", or None if unknown."""
    if not model:
        return None
    return PROFILES.get(model.split("/", 1)[0].strip().upper())
