import {
  DOMAIN,
  type AreaRegistryEntry,
  type DeviceRegistryEntry,
  type HomeAssistant,
  type LovelaceBadgeConfig,
  type LovelaceCardConfig,
  type LovelaceConfig,
  type LovelaceSectionConfig,
  type LovelaceViewConfig,
  type LovelaceViewHeaderConfig,
} from "./ha";
import { localizer, type Key, type Localize } from "./localize";

export const STRATEGY_TYPE = "philips-air-local";

export interface PhilipsAirStrategyConfig {
  type: string;
  /** Ids of the devices to show, in this order; every device when left out. */
  devices?: string[];
  /** Whether a page first shows every device at a glance, when there are two or more; on by default. */
  overview?: boolean;
  /** Whether each device's page ends with its diagnostics; on by default. */
  diagnostics?: boolean;
}

export type Kind = "purifier" | "humidifier" | "device";

/** An entity of a device and what it is. */
export interface Entity {
  id: string;
  domain: string;
  /** Its translation key, else its device class, else its domain. */
  key: string;
  category: "config" | "diagnostic" | undefined;
  /** A measurement, worth a trend graph. */
  measured: boolean;
}

export interface Device {
  id: string;
  name: string;
  /** Its name; where devices share one, with its area, and then a number. */
  title: string;
  /** Where devices share a name and an area: which of them it is, from 1. */
  number: number | undefined;
  kind: Kind;
  area: AreaRegistryEntry | undefined;
  registry: DeviceRegistryEntry | undefined;
  entities: Entity[];
}

type Section = "controls" | "air" | "filters" | "settings" | "diagnostics";

/** Each filter countdown: its percent left, hours left, problem sensor and reset button. */
const FILTERS = [
  ["filter_life", "filter_hours_left", "filter", "reset_filter"],
  [
    "filter_cleaning",
    "filter_cleaning_hours_left",
    "filter_cleaning",
    "reset_filter_cleaning",
  ],
] as const;
/** What each reset asks first: which countdown starts over, and when to do it. */
const RESET_CONFIRMATIONS = new Map<string, Key>([
  ["reset_filter", "reset_replacement_confirmation"],
  ["reset_filter_cleaning", "reset_cleaning_confirmation"],
]);
const FILTER_KEYS = new Set<string>(FILTERS.flat());
const FILTER_PERCENT = new Set<string>(FILTERS.map(([percent]) => percent));
const FILTER_RESETS = new Set<string>(FILTERS.map((filter) => filter[3]));

/** Entities shown with the controls, whatever their category. */
const CONTROL_KEYS = new Set([
  "fan_speed",
  "timer",
  "timer_remaining",
  "water_tank",
  "assembly",
  "water_shutdown",
]);

/** Shown on top of a device's page: what tells the state of the air at a glance. */
const BADGE_KEYS = ["air_quality", "pm25", "humidity", "temperature"];

/** The order within a section; anything else comes after, by entity id. */
const ORDER = [
  // Controls
  "purifier",
  "humidifier",
  "fan_speed",
  "timer",
  "timer_remaining",
  "water_tank",
  "assembly",
  "water_shutdown",
  // Air
  "air_quality",
  "pm25",
  "allergen_index",
  "gas_level",
  "humidity",
  "temperature",
  // Filters: every countdown, then the buttons that start them over
  ...FILTERS.flatMap(([percent, hours, problem]) => [percent, hours, problem]),
  ...FILTER_RESETS,
  // Settings
  "display_backlight",
  "lamp_mode",
  "ambient_light_mode",
  "preferred_index",
  "child_lock",
  "beep",
  "auto_plus",
  "standby_sensors",
  "auto_quickdry",
  "quickdry",
  // Diagnostics
  "signal_strength",
  "last_restart",
  "error_code",
  "free_memory",
  "unknown_error",
  "request_status",
];

/** The measurements a device is for, shown as gauges, and their scales. */
const GAUGE_KEYS: Record<Kind, readonly string[]> = {
  purifier: ["pm25", "allergen_index"],
  humidifier: ["humidity"],
  device: [],
};

/** Shown at a glance next to the gauges, where a device measures them. */
const GLANCE_KEYS = ["humidity", "temperature"];

interface Scale {
  min: number;
  max: number;
  /** Where each band starts, and its colour. */
  bands: readonly (readonly [number, string])[];
}

/** Philips' light ring, from good to very poor: blue, blue-violet, red-violet, red. */
const RING = [
  "var(--blue-color)",
  "var(--indigo-color)",
  "var(--purple-color)",
  "var(--red-color)",
] as const;
const ring = (starts: readonly number[]) =>
  starts.map((start, index) => [start, RING[index] ?? RING[3]] as const);

const SCALES: Partial<Record<string, Scale>> = {
  // µg/m³, as the ring of Philips' European purifiers takes it.
  pm25: { min: 0, max: 100, bands: ring([0, 13, 36, 56]) },
  allergen_index: { min: 1, max: 12, bands: ring([1, 4, 7, 10]) },
  // Too dry, dry, comfortable, damp, too damp.
  humidity: {
    min: 0,
    max: 100,
    bands: [
      [0, "var(--orange-color)"],
      [30, "var(--amber-color)"],
      [40, "var(--green-color)"],
      [60, "var(--light-blue-color)"],
      [70, "var(--blue-color)"],
    ],
  },
};

const KIND_ICONS: Record<Kind, string> = {
  purifier: "mdi:air-purifier",
  humidifier: "mdi:air-humidifier",
  device: "mdi:fan",
};

const OVERVIEW_PATH = "overview";

const SECTIONS: readonly (readonly [Section, Key, string])[] = [
  ["controls", "controls", "mdi:tune-variant"],
  ["air", "air", "mdi:weather-windy"],
  ["filters", "filters", "mdi:air-filter"],
  ["settings", "settings", "mdi:cog"],
  ["diagnostics", "diagnostics", "mdi:stethoscope"],
];

/** The devices of the integration with their enabled, visible entities, by name. */
export const findDevices = (hass: HomeAssistant): Device[] => {
  const found = new Map<string, Entity[]>();
  for (const entry of Object.values(hass.entities)) {
    if (entry?.platform !== DOMAIN || !entry.device_id || entry.hidden) continue;
    const [domain = ""] = entry.entity_id.split(".");
    const attributes = hass.states[entry.entity_id]?.attributes ?? {};
    const deviceClass = attributes.device_class;
    const entities = found.get(entry.device_id) ?? [];
    entities.push({
      id: entry.entity_id,
      domain,
      key:
        entry.translation_key ??
        (typeof deviceClass === "string" ? deviceClass : domain),
      category: entry.entity_category,
      measured: typeof attributes.state_class === "string",
    });
    found.set(entry.device_id, entities);
  }
  const devices = [...found].map(([id, entities]): Device => {
    const registry = hass.devices[id];
    const domains = new Set(entities.map((entity) => entity.domain));
    const name = registry?.name_by_user ?? registry?.name ?? id;
    return {
      id,
      name,
      title: name,
      number: undefined,
      area: registry?.area_id ? hass.areas?.[registry.area_id] : undefined,
      kind: domains.has("fan")
        ? "purifier"
        : domains.has("humidifier")
          ? "humidifier"
          : "device",
      registry,
      entities: entities.sort(byOrder),
    };
  });
  entitle(devices, Object.keys(hass.devices));
  return devices.sort((a, b) =>
    a.title.localeCompare(b.title, undefined, { numeric: true }),
  );
};

/** Devices sharing a name, by their titles. */
const sharing = (devices: Device[], title: (device: Device) => string): Device[] => {
  const counts = new Map<string, number>();
  for (const device of devices) {
    counts.set(title(device), (counts.get(title(device)) ?? 0) + 1);
  }
  return devices.filter((device) => (counts.get(title(device)) ?? 0) > 1);
};

/**
 * Tell apart devices that share a name, such as identical purifiers: by their
 * area, and where that is shared too, by a number in the order they were added.
 */
const entitle = (devices: Device[], added: readonly string[]): void => {
  for (const device of sharing(devices, (device) => device.name)) {
    if (device.area) device.title = `${device.name} · ${device.area.name}`;
  }
  const rank = (device: Device) => added.indexOf(device.id);
  const numbers = new Map<string, number>();
  const alike = sharing(devices, (device) => device.title).sort(
    (a, b) => rank(a) - rank(b),
  );
  for (const device of alike) {
    const number = (numbers.get(device.title) ?? 0) + 1;
    numbers.set(device.title, number);
    device.number = number;
    device.title = `${device.title} ${String(number)}`;
  }
};

const rank = (entity: Entity): number => {
  const index = ORDER.indexOf(entity.key);
  return index === -1 ? ORDER.length : index;
};

const byOrder = (a: Entity, b: Entity): number =>
  rank(a) - rank(b) || a.id.localeCompare(b.id);

export const sectionOf = (entity: Entity): Section => {
  if (entity.domain === "fan" || entity.domain === "humidifier") return "controls";
  if (CONTROL_KEYS.has(entity.key)) return "controls";
  if (FILTER_KEYS.has(entity.key)) return "filters";
  if (entity.category === "diagnostic") return "diagnostics";
  if (entity.category === "config") return "settings";
  // A problem of a kind not known yet belongs with the controls, where it is seen.
  if (entity.domain === "binary_sensor") return "controls";
  if (entity.domain === "sensor") return "air";
  return "settings";
};

const columns = (count: number) => ({ grid_options: { columns: count } });

/** A measurement on its scale, with a needle over coloured bands. */
const gaugeFor = (entity: Entity): LovelaceCardConfig[] => {
  const scale = SCALES[entity.key];
  if (!scale) return [];
  return [
    {
      type: "gauge",
      entity: entity.id,
      name: { type: "entity" },
      min: scale.min,
      max: scale.max,
      needle: true,
      segments: scale.bands.map(([from, color]) => ({ from, color })),
      ...columns(6),
    },
  ];
};

/** How the main measurement went over the last day. */
const historyOf = (entity: Entity | undefined): LovelaceCardConfig[] =>
  entity
    ? [
        {
          type: "history-graph",
          entities: [entity.id],
          hours_to_show: 24,
          ...columns(12),
        },
      ]
    : [];

/** A humidifier in a row: its target and modes, for the overview. */
const humidifierTile = (entity: Entity): LovelaceCardConfig => ({
  type: "tile",
  entity: entity.id,
  name: { type: "entity" },
  vertical: false,
  features_position: "bottom",
  features: [{ type: "target-humidity" }, { type: "humidifier-modes", style: "icons" }],
  ...columns(12),
});

/** The card that shows and changes one entity best. */
export const cardFor = (entity: Entity, t: Localize): LovelaceCardConfig => {
  // The entity's own name: the page is the device's already.
  const tile = (options: Record<string, unknown>): LovelaceCardConfig => ({
    type: "tile",
    entity: entity.id,
    name: { type: "entity" },
    ...options,
  });
  switch (entity.domain) {
    case "fan":
      return tile({
        vertical: false,
        features_position: "bottom",
        features: [{ type: "fan-speed" }, { type: "fan-preset-modes", style: "icons" }],
        ...columns(12),
      });
    case "humidifier":
      return {
        type: "humidifier",
        entity: entity.id,
        features: [{ type: "humidifier-modes", style: "icons" }],
        ...columns(12),
      };
    case "select":
      return tile({ features: [{ type: "select-options" }], ...columns(12) });
    case "switch":
      return tile({ features: [{ type: "toggle" }], ...columns(6) });
    case "button": {
      const confirmation = RESET_CONFIRMATIONS.get(entity.key);
      if (confirmation === undefined) {
        return tile({ features: [{ type: "button" }], ...columns(6) });
      }
      // The count it replaces is gone for good, so it asks first; the
      // button feature would not.
      const press = {
        action: "perform-action",
        perform_action: "button.press",
        target: { entity_id: entity.id },
        confirmation: { text: t(confirmation) },
      };
      return tile({
        hide_state: true,
        tap_action: press,
        icon_tap_action: press,
        ...columns(6),
      });
    }
    case "sensor":
      if (FILTER_PERCENT.has(entity.key)) {
        return tile({
          features: [{ type: "bar-gauge", min: 0, max: 100 }],
          ...columns(6),
        });
      }
      if (entity.measured) {
        return tile({
          features: [{ type: "trend-graph", hours_to_show: 24 }],
          ...columns(6),
        });
      }
      return tile(columns(6));
    default:
      return tile(columns(6));
  }
};

const badge = (
  entity: string,
  extra: Record<string, unknown> = {},
): LovelaceBadgeConfig => ({
  type: "entity",
  entity,
  ...extra,
});

/** A device's entities of these keys, in this order. */
const withKeys = (device: Device, keys: readonly string[]): Entity[] =>
  keys.flatMap((key) => device.entities.filter((entity) => entity.key === key));

/** Each problem of a device, shown while there is one. */
const problemsOf = (device: Device): LovelaceBadgeConfig[] =>
  device.entities
    .filter(
      (entity) =>
        entity.domain === "binary_sensor" &&
        (sectionOf(entity) !== "diagnostics" || entity.key === "unknown_error"),
    )
    .map((entity) =>
      badge(entity.id, {
        visibility: [{ condition: "state", entity: entity.id, state: "on" }],
      }),
    );

/** The values worth a glance, and every problem while there is one. */
const badgesOf = (device: Device): LovelaceBadgeConfig[] => [
  ...withKeys(device, BADGE_KEYS).map((entity) => badge(entity.id)),
  ...problemsOf(device),
];

/** Text shown as it is, though the markdown card renders templates. */
const literal = (text: string): string =>
  /\{[{%#]/.test(text) ? `{% raw %}${text}{% endraw %}` : text;

/** The device's name, with where it stands and what model it is. */
const headerOf = (device: Device): LovelaceViewHeaderConfig => {
  const name = device.number ? `${device.name} ${String(device.number)}` : device.name;
  const about = [device.area?.name, device.registry?.model_id ?? device.registry?.model]
    .filter((part) => part)
    .join(" · ");
  return {
    layout: "responsive",
    badges_position: "bottom",
    card: {
      type: "markdown",
      text_only: true,
      content: literal(about ? `## ${name}\n${about}` : `## ${name}`),
    },
  };
};

/** One device at a glance: what it does, what it measures and its filters. */
const glanceOf = (device: Device, page: string, t: Localize): LovelaceSectionConfig => {
  const gauged = GAUGE_KEYS[device.kind];
  const gauges = withKeys(device, gauged);
  return {
    type: "grid",
    cards: [
      {
        type: "heading",
        heading: device.title,
        icon: device.area?.icon ?? KIND_ICONS[device.kind],
        tap_action: { action: "navigate", navigation_path: page },
        badges: problemsOf(device),
      },
      ...device.entities
        .filter((entity) => entity.domain === "fan" || entity.domain === "humidifier")
        .map((entity) =>
          entity.domain === "humidifier" ? humidifierTile(entity) : cardFor(entity, t),
        ),
      ...gauges.flatMap(gaugeFor),
      ...withKeys(
        device,
        GLANCE_KEYS.filter((key) => !gauged.includes(key)),
      ).map((entity): LovelaceCardConfig => ({
        type: "tile",
        entity: entity.id,
        name: { type: "entity" },
        ...columns(6),
      })),
      ...device.entities
        .filter(
          (entity) => entity.domain === "sensor" && FILTER_PERCENT.has(entity.key),
        )
        .map((entity) => cardFor(entity, t)),
    ],
  };
};

const deviceInfo = (device: Device, t: Localize): LovelaceCardConfig[] => {
  const registry = device.registry;
  const lines = [
    [t("model"), registry?.model_id ?? registry?.model],
    [t("firmware"), registry?.sw_version],
    [t("wifi"), registry?.hw_version],
  ].flatMap(([label, value]) => (value ? [`**${label ?? ""}:** ${value}`] : []));
  return lines.length > 0 ? [{ type: "markdown", content: lines.join("  \n") }] : [];
};

const sectionsOf = (
  device: Device,
  t: Localize,
  diagnostics: boolean,
): LovelaceSectionConfig[] =>
  SECTIONS.flatMap(([section, title, icon]): LovelaceSectionConfig[] => {
    if (section === "diagnostics" && !diagnostics) return [];
    const entities = device.entities.filter((entity) => sectionOf(entity) === section);
    const cards: LovelaceCardConfig[] = [];
    if (section === "filters") {
      // Each filter's problem as a badge of the heading, its counters as cards.
      const problems = entities.filter((entity) => entity.domain === "binary_sensor");
      cards.push(
        {
          type: "heading",
          heading: t(title),
          icon,
          badges: problems.map((entity) => ({ type: "entity", entity: entity.id })),
        },
        ...entities
          .filter((entity) => entity.domain !== "binary_sensor")
          .map((entity) => cardFor(entity, t)),
      );
    } else if (section === "air") {
      // What the device is for on its scale, its other measurements, then
      // how the main one went.
      const gauged = new Set(GAUGE_KEYS[device.kind]);
      const gauges = entities.filter(
        (entity) => gauged.has(entity.key) && SCALES[entity.key],
      );
      cards.push(
        { type: "heading", heading: t(title), icon },
        ...gauges.flatMap(gaugeFor),
        ...entities
          .filter((entity) => !gauges.includes(entity))
          .map((entity) => cardFor(entity, t)),
        ...historyOf(gauges[0]),
      );
    } else if (section === "diagnostics") {
      cards.push(
        {
          type: "heading",
          heading: t(title),
          icon,
          // The device's page: disabled diagnostic entities and the diagnostics file.
          tap_action: {
            action: "navigate",
            navigation_path: `/config/devices/device/${device.id}`,
          },
        },
        ...entities.map((entity) => cardFor(entity, t)),
        ...deviceInfo(device, t),
      );
    } else {
      cards.push(
        { type: "heading", heading: t(title), icon },
        ...entities.map((entity) => cardFor(entity, t)),
      );
    }
    return cards.length > 1 ? [{ type: "grid", cards }] : [];
  });

/** A URL path from a device's name: lower case letters, digits and dashes. */
export const pathFor = (name: string, taken: Set<string>): string => {
  const base =
    name
      .toLowerCase()
      .replaceAll("ł", "l")
      .normalize("NFKD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "device";
  let path = base;
  for (let n = 2; taken.has(path); n++) path = `${base}-${String(n)}`;
  taken.add(path);
  return path;
};

/**
 * Where the pages of the dashboard shown are, to lead from one to another:
 * relative to the page shown when that is not known.
 */
const dashboardPath = (): string => {
  if (typeof location === "undefined") return "";
  const [, dashboard] = location.pathname.split("/");
  return dashboard ? `/${dashboard}/` : "";
};

/**
 * Every device at a glance where there are two or more, then one page per
 * device: controls, air, filters, settings and diagnostics.
 */
export const buildDashboard = (
  config: Partial<PhilipsAirStrategyConfig>,
  hass: HomeAssistant,
): LovelaceConfig => {
  const t = localizer(hass.locale.language);
  let devices = findDevices(hass);
  if (config.devices) {
    const wanted = config.devices;
    devices = wanted.flatMap((id) => devices.filter((device) => device.id === id));
  }
  const overview = (config.overview ?? true) && devices.length > 1;
  const taken = new Set<string>(overview ? [OVERVIEW_PATH] : []);
  const pages = devices.map((device) => ({
    device,
    path: pathFor(device.title, taken),
  }));
  const views = pages.map(({ device, path }): LovelaceViewConfig => ({
    title: device.title,
    path,
    type: "sections",
    max_columns: 4,
    dense_section_placement: true,
    header: headerOf(device),
    badges: badgesOf(device),
    sections: sectionsOf(device, t, config.diagnostics ?? true),
  }));
  if (overview) {
    const base = dashboardPath();
    views.unshift({
      title: t("overview"),
      path: OVERVIEW_PATH,
      type: "sections",
      max_columns: 4,
      dense_section_placement: true,
      sections: pages.map(({ device, path }) => glanceOf(device, `${base}${path}`, t)),
    });
  }
  if (views.length === 0) {
    views.push({
      title: "Philips Air",
      path: "devices",
      type: "sections",
      sections: [
        {
          type: "grid",
          cards: [
            {
              type: "markdown",
              content: `${t("empty")}\n\n[${t("add")}](/_my_redirect/config_flow_start?domain=${DOMAIN})`,
            },
          ],
        },
      ],
    });
  }
  return { title: "Philips Air", views };
};

export class PhilipsAirDashboardStrategy extends HTMLElement {
  /** Regenerate when devices, their entities or areas are added, renamed or changed. */
  static readonly registryDependencies = ["entities", "devices", "areas"];

  static generate(
    config: Partial<PhilipsAirStrategyConfig>,
    hass: HomeAssistant,
  ): Promise<LovelaceConfig> {
    return Promise.resolve(buildDashboard(config, hass));
  }
}
