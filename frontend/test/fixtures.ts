import type { EntityRegistryDisplayEntry, HassEntity, HomeAssistant } from "../src/ha";

interface Spec {
  device: string;
  tk?: string;
  category?: "config" | "diagnostic";
  deviceClass?: string;
  measured?: boolean;
  hidden?: boolean;
  platform?: string;
}

/** An AC4220 and an HU5710 as the integration adds them, plus what must be left out. */
const SPECS: Record<string, Spec> = {
  "fan.purifier": { device: "p1", tk: "purifier" },
  "sensor.purifier_temperature": {
    device: "p1",
    deviceClass: "temperature",
    measured: true,
  },
  "sensor.purifier_pm2_5": { device: "p1", deviceClass: "pm25", measured: true },
  "sensor.purifier_air_quality": {
    device: "p1",
    tk: "air_quality",
    deviceClass: "enum",
  },
  "sensor.purifier_allergen_index": {
    device: "p1",
    tk: "allergen_index",
    measured: true,
  },
  "sensor.purifier_gas_level": { device: "p1", tk: "gas_level", measured: true },
  "sensor.purifier_humidity": { device: "p1", deviceClass: "humidity", measured: true },
  "sensor.purifier_fan_speed": { device: "p1", tk: "fan_speed", measured: true },
  "sensor.purifier_timer_remaining": { device: "p1", tk: "timer_remaining" },
  "sensor.purifier_filter_life": { device: "p1", tk: "filter_life", measured: true },
  "sensor.purifier_filter_replacement_in": {
    device: "p1",
    tk: "filter_hours_left",
    measured: true,
  },
  "sensor.purifier_filter_cleaning": {
    device: "p1",
    tk: "filter_cleaning",
    measured: true,
  },
  "sensor.purifier_filter_cleaning_in": {
    device: "p1",
    tk: "filter_cleaning_hours_left",
    measured: true,
  },
  "binary_sensor.purifier_filter": {
    device: "p1",
    tk: "filter",
    deviceClass: "problem",
  },
  "binary_sensor.purifier_filter_cleaning": {
    device: "p1",
    tk: "filter_cleaning",
    deviceClass: "problem",
  },
  "select.purifier_timer": { device: "p1", tk: "timer", category: "config" },
  "select.purifier_display_brightness": {
    device: "p1",
    tk: "display_backlight",
    category: "config",
  },
  "select.purifier_light": { device: "p1", tk: "lamp_mode", category: "config" },
  "select.purifier_display_shows": {
    device: "p1",
    tk: "preferred_index",
    category: "config",
  },
  "switch.purifier_beep": { device: "p1", tk: "beep", category: "config" },
  "switch.purifier_child_lock": { device: "p1", tk: "child_lock", category: "config" },
  "button.purifier_reset_filter_cleaning": {
    device: "p1",
    tk: "reset_filter_cleaning",
    category: "config",
  },
  "button.purifier_reset_filter_replacement": {
    device: "p1",
    tk: "reset_filter",
    category: "config",
  },
  "button.purifier_request_status": {
    device: "p1",
    tk: "request_status",
    category: "diagnostic",
  },
  "sensor.purifier_signal_strength": {
    device: "p1",
    deviceClass: "signal_strength",
    category: "diagnostic",
    measured: true,
  },
  "binary_sensor.purifier_unknown_error": {
    device: "p1",
    tk: "unknown_error",
    category: "diagnostic",
    deviceClass: "problem",
  },
  "sensor.purifier_hidden": { device: "p1", tk: "gas_level", hidden: true },

  "humidifier.humidifier": { device: "h1", tk: "humidifier" },
  "sensor.humidifier_humidity": {
    device: "h1",
    deviceClass: "humidity",
    measured: true,
  },
  "sensor.humidifier_temperature": {
    device: "h1",
    deviceClass: "temperature",
    measured: true,
  },
  "sensor.humidifier_fan_speed": { device: "h1", tk: "fan_speed", measured: true },
  "binary_sensor.humidifier_water_tank": {
    device: "h1",
    tk: "water_tank",
    deviceClass: "problem",
  },
  "binary_sensor.humidifier_assembly": {
    device: "h1",
    tk: "assembly",
    deviceClass: "problem",
  },
  "binary_sensor.humidifier_water_shutdown": {
    device: "h1",
    tk: "water_shutdown",
    deviceClass: "problem",
  },
  "sensor.humidifier_filter_cleaning": {
    device: "h1",
    tk: "filter_cleaning",
    measured: true,
  },
  "sensor.humidifier_filter_cleaning_in": {
    device: "h1",
    tk: "filter_cleaning_hours_left",
    measured: true,
  },
  "binary_sensor.humidifier_filter_cleaning": {
    device: "h1",
    tk: "filter_cleaning",
    deviceClass: "problem",
  },
  "select.humidifier_ambient_light": {
    device: "h1",
    tk: "ambient_light_mode",
    category: "config",
  },
  "switch.humidifier_quickdry": { device: "h1", tk: "quickdry", category: "config" },

  "light.kitchen": { device: "k1", platform: "shelly" },
};

export const hass = (language = "pl"): HomeAssistant => {
  const entities: Record<string, EntityRegistryDisplayEntry> = {};
  const states: Record<string, HassEntity> = {};
  for (const [id, spec] of Object.entries(SPECS)) {
    entities[id] = {
      entity_id: id,
      device_id: spec.device,
      platform: spec.platform ?? "philips_air_local",
      ...(spec.tk ? { translation_key: spec.tk } : {}),
      ...(spec.category ? { entity_category: spec.category } : {}),
      ...(spec.hidden ? { hidden: true } : {}),
    };
    states[id] = {
      entity_id: id,
      state: "on",
      attributes: {
        ...(spec.deviceClass ? { device_class: spec.deviceClass } : {}),
        ...(spec.measured ? { state_class: "measurement" } : {}),
      },
    };
  }
  return {
    locale: { language },
    entities,
    states,
    areas: {
      salon: { area_id: "salon", name: "Salon", icon: "mdi:sofa" },
      sypialnia: { area_id: "sypialnia", name: "Sypialnia", icon: null },
    },
    devices: {
      p1: {
        id: "p1",
        name: "AC4220",
        name_by_user: "Oczyszczacz",
        model: "AC4220",
        model_id: "AC4220/12",
        sw_version: "0.2.3",
        hw_version: "AWS_Philips_AIR_Combo@86",
      },
      h1: {
        id: "h1",
        name: "Nawilżacz",
        name_by_user: null,
        model: "HU5710",
        model_id: "HU5710/00",
        sw_version: null,
        hw_version: null,
      },
    },
  };
};

/**
 * The same, with copies of the purifier added after it: identical devices,
 * each in the area given, with entities of their own.
 */
export const withTwins = (
  base: HomeAssistant,
  twins: readonly { id: string; area?: string }[],
): HomeAssistant => {
  const entities = { ...base.entities };
  const states = { ...base.states };
  const devices = { ...base.devices };
  for (const { id, area } of twins) {
    const original = base.devices.p1;
    if (original) devices[id] = { ...original, id, area_id: area ?? null };
    for (const entry of Object.values(base.entities)) {
      if (entry?.device_id !== "p1") continue;
      const copy = entry.entity_id.replace(".purifier", `.${id}`);
      entities[copy] = { ...entry, entity_id: copy, device_id: id };
      const state = base.states[entry.entity_id];
      if (state) states[copy] = { ...state, entity_id: copy };
    }
  }
  return { ...base, entities, states, devices };
};
