import { describe, expect, it } from "vitest";
import { afterEach, vi } from "vitest";
import type { LovelaceCardConfig, LovelaceConfig, LovelaceViewConfig } from "../src/ha";
import {
  buildDashboard,
  cardFor,
  findDevices,
  pathFor,
  PhilipsAirDashboardStrategy,
  sectionOf,
  type Entity,
} from "../src/strategy";
import { localizer } from "../src/localize";
import { hass, withTwins } from "./fixtures";

const entity = (overrides: Partial<Entity>): Entity => ({
  id: "sensor.x",
  domain: "sensor",
  key: "x",
  category: undefined,
  measured: false,
  ...overrides,
});

/** The entities of each section of a view, by its heading. */
const sections = (view: LovelaceViewConfig | undefined) =>
  Object.fromEntries(
    (view?.sections ?? []).map((section) => {
      const [heading, ...cards] = section.cards;
      return [String(heading?.heading), cards];
    }),
  );

const entities = (cards: LovelaceCardConfig[] | undefined) =>
  (cards ?? []).map((card) => card.entity ?? card.type);

/** A view of the dashboard by its path. */
const page = (dashboard: LovelaceConfig, path: string) =>
  dashboard.views.find((view) => view.path === path);

describe("devices", () => {
  it("finds every device of the integration by name, with its visible entities", () => {
    const devices = findDevices(hass());

    expect(devices.map((device) => [device.id, device.name, device.kind])).toEqual([
      ["h1", "Nawilżacz", "humidifier"],
      ["p1", "Oczyszczacz", "purifier"],
    ]);
    const purifier = devices[1];
    expect(purifier?.entities.map((e) => e.id)).not.toContain("sensor.purifier_hidden");
    expect(purifier?.entities.find((e) => e.id === "sensor.purifier_pm2_5")?.key).toBe(
      "pm25",
    );
  });
});

describe("purifier page", () => {
  const view = page(buildDashboard({}, hass()), "oczyszczacz");
  const by = sections(view);

  it("is a page of sections named after the device", () => {
    // Named, not an icon, so its tab tells one device from another.
    expect(view?.title).toBe("Oczyszczacz");
    expect(view?.icon).toBeUndefined();
    expect(view?.path).toBe("oczyszczacz");
    expect(Object.keys(by)).toEqual([
      "Sterowanie",
      "Powietrze",
      "Filtry",
      "Ustawienia",
      "Diagnostyka",
    ]);
  });

  it("starts with the fan, its speeds and presets, and the timer", () => {
    expect(by.Sterowanie?.[0]).toEqual({
      type: "tile",
      entity: "fan.purifier",
      name: { type: "entity" },
      vertical: false,
      features_position: "bottom",
      features: [{ type: "fan-speed" }, { type: "fan-preset-modes", style: "icons" }],
      grid_options: { columns: 12 },
    });
    expect(entities(by.Sterowanie)).toEqual([
      "fan.purifier",
      "sensor.purifier_fan_speed",
      "select.purifier_timer",
      "sensor.purifier_timer_remaining",
    ]);
  });

  it("shows the air: what it cleans on Philips' scale, then each trend", () => {
    expect(entities(by.Powietrze)).toEqual([
      "sensor.purifier_pm2_5",
      "sensor.purifier_allergen_index",
      "sensor.purifier_air_quality",
      "sensor.purifier_gas_level",
      "sensor.purifier_humidity",
      "sensor.purifier_temperature",
      "history-graph",
    ]);
    const ring = (from: number[]) =>
      ["blue", "indigo", "purple", "red"].map((color, index) => ({
        from: from[index],
        color: `var(--${color}-color)`,
      }));
    expect(by.Powietrze?.[0]).toEqual({
      type: "gauge",
      entity: "sensor.purifier_pm2_5",
      name: { type: "entity" },
      min: 0,
      max: 100,
      needle: true,
      segments: ring([0, 13, 36, 56]),
      grid_options: { columns: 6 },
    });
    expect(by.Powietrze?.[1]).toMatchObject({
      min: 1,
      max: 12,
      segments: ring([1, 4, 7, 10]),
    });
    expect(by.Powietrze?.[2]?.features).toBeUndefined();
    expect(by.Powietrze?.[3]?.features).toEqual([
      { type: "trend-graph", hours_to_show: 24 },
    ]);
    expect(by.Powietrze?.[6]).toEqual({
      type: "history-graph",
      entities: ["sensor.purifier_pm2_5"],
      hours_to_show: 24,
      grid_options: { columns: 12 },
    });
  });

  it("is headed by the device's name and model", () => {
    expect(view?.dense_section_placement).toBe(true);
    expect(view?.header).toEqual({
      layout: "responsive",
      badges_position: "bottom",
      card: { type: "markdown", text_only: true, content: "## Oczyszczacz\nAC4220/12" },
    });
  });

  it("shows each filter as a gauge and its problem in the heading", () => {
    const heading = view?.sections[2]?.cards[0];
    expect(heading?.badges).toEqual([
      { type: "entity", entity: "binary_sensor.purifier_filter" },
      { type: "entity", entity: "binary_sensor.purifier_filter_cleaning" },
    ]);
    expect(entities(by.Filtry)).toEqual([
      "sensor.purifier_filter_life",
      "sensor.purifier_filter_replacement_in",
      "sensor.purifier_filter_cleaning",
      "sensor.purifier_filter_cleaning_in",
      "button.purifier_reset_filter_replacement",
      "button.purifier_reset_filter_cleaning",
    ]);
    expect(by.Filtry?.[0]?.features).toEqual([{ type: "bar-gauge", min: 0, max: 100 }]);
  });

  it("asks before a filter's countdown starts over, naming which", () => {
    const press = (entity_id: string, text: string) => ({
      action: "perform-action",
      perform_action: "button.press",
      target: { entity_id },
      confirmation: { text },
    });
    const replacement = press(
      "button.purifier_reset_filter_replacement",
      "Zacząć od nowa odliczanie do wymiany filtra? Zrób to dopiero po założeniu nowego filtra. Odliczanie do czyszczenia też zacznie się od nowa.",
    );
    expect(by.Filtry?.[4]).toEqual({
      type: "tile",
      entity: "button.purifier_reset_filter_replacement",
      name: { type: "entity" },
      hide_state: true,
      tap_action: replacement,
      icon_tap_action: replacement,
      grid_options: { columns: 6 },
    });
    expect(by.Filtry?.[4]?.features).toBeUndefined();
    expect(by.Filtry?.[5]?.tap_action).toEqual(
      press(
        "button.purifier_reset_filter_cleaning",
        "Zacząć od nowa odliczanie do czyszczenia filtra? Zrób to po wyczyszczeniu filtra.",
      ),
    );
  });

  it("puts the settings together: choices in full, switches in halves", () => {
    expect(entities(by.Ustawienia)).toEqual([
      "select.purifier_display_brightness",
      "select.purifier_light",
      "select.purifier_display_shows",
      "switch.purifier_child_lock",
      "switch.purifier_beep",
    ]);
    expect(by.Ustawienia?.[0]?.features).toEqual([{ type: "select-options" }]);
    expect(by.Ustawienia?.[3]).toMatchObject({
      features: [{ type: "toggle" }],
      grid_options: { columns: 6 },
    });
  });

  it("ends with the diagnostics, the device's versions and a way to its page", () => {
    const heading = view?.sections[4]?.cards[0];
    expect(heading?.tap_action).toEqual({
      action: "navigate",
      navigation_path: "/config/devices/device/p1",
    });
    expect(entities(by.Diagnostyka)).toEqual([
      "sensor.purifier_signal_strength",
      "binary_sensor.purifier_unknown_error",
      "button.purifier_request_status",
      "markdown",
    ]);
    expect(by.Diagnostyka?.[2]?.features).toEqual([{ type: "button" }]);
    expect(by.Diagnostyka?.[3]?.content).toBe(
      "**Model:** AC4220/12  \n**Oprogramowanie:** 0.2.3  \n**Moduł Wi-Fi:** AWS_Philips_AIR_Combo@86",
    );
  });

  it("puts the air on top, and each problem while there is one", () => {
    expect(view?.badges?.slice(0, 4)).toEqual([
      { type: "entity", entity: "sensor.purifier_air_quality" },
      { type: "entity", entity: "sensor.purifier_pm2_5" },
      { type: "entity", entity: "sensor.purifier_humidity" },
      { type: "entity", entity: "sensor.purifier_temperature" },
    ]);
    expect(view?.badges?.slice(4).map((badge) => badge.entity)).toEqual([
      "binary_sensor.purifier_filter",
      "binary_sensor.purifier_filter_cleaning",
      "binary_sensor.purifier_unknown_error",
    ]);
    expect(view?.badges?.[4]?.visibility).toEqual([
      { condition: "state", entity: "binary_sensor.purifier_filter", state: "on" },
    ]);
  });
});

describe("humidifier page", () => {
  const view = page(buildDashboard({}, hass("en")), "nawilzacz");
  const by = sections(view);

  it("controls the humidifier with its target and modes, next to its problems", () => {
    expect(view?.path).toBe("nawilzacz");
    expect(by.Controls?.[0]).toEqual({
      type: "humidifier",
      entity: "humidifier.humidifier",
      features: [{ type: "humidifier-modes", style: "icons" }],
      grid_options: { columns: 12 },
    });
    expect(entities(by.Controls)).toEqual([
      "humidifier.humidifier",
      "sensor.humidifier_fan_speed",
      "binary_sensor.humidifier_water_tank",
      "binary_sensor.humidifier_assembly",
      "binary_sensor.humidifier_water_shutdown",
    ]);
  });

  it("shows the humidity on a scale from too dry to too damp", () => {
    expect(entities(by.Air)).toEqual([
      "sensor.humidifier_humidity",
      "sensor.humidifier_temperature",
      "history-graph",
    ]);
    expect(by.Air?.[0]?.segments).toEqual([
      { from: 0, color: "var(--orange-color)" },
      { from: 30, color: "var(--amber-color)" },
      { from: 40, color: "var(--green-color)" },
      { from: 60, color: "var(--light-blue-color)" },
      { from: 70, color: "var(--blue-color)" },
    ]);
  });

  it("leaves out what it has none of, and versions it does not know", () => {
    expect(Object.keys(by)).toEqual([
      "Controls",
      "Air",
      "Filters",
      "Settings",
      "Diagnostics",
    ]);
    expect(entities(by.Diagnostics)).toEqual(["markdown"]);
    expect(by.Diagnostics?.[0]?.content).toBe("**Model:** HU5710/00");
  });
});

describe("options", () => {
  it("shows the chosen devices in the chosen order", () => {
    const views = buildDashboard({ devices: ["p1", "gone", "h1"] }, hass()).views;
    expect(views.map((view) => view.title)).toEqual([
      "Przegląd",
      "Oczyszczacz",
      "Nawilżacz",
    ]);
  });

  it("leaves the diagnostics out when asked", () => {
    const view = page(
      buildDashboard({ diagnostics: false }, hass("en")),
      "oczyszczacz",
    );
    expect(Object.keys(sections(view))).not.toContain("Diagnostics");
  });

  it("leaves the overview out when asked, or with one device", () => {
    const titles = (dashboard: LovelaceConfig) =>
      dashboard.views.map((view) => view.title);
    expect(titles(buildDashboard({ overview: false }, hass()))).toEqual([
      "Nawilżacz",
      "Oczyszczacz",
    ]);
    expect(titles(buildDashboard({ devices: ["p1"] }, hass()))).toEqual([
      "Oczyszczacz",
    ]);
  });

  it("says how to add a device when there is none", () => {
    const empty = { ...hass("en"), entities: {} };
    const dashboard = buildDashboard({}, empty);
    expect(dashboard.views).toHaveLength(1);
    expect(dashboard.views[0]?.sections[0]?.cards[0]).toEqual({
      type: "markdown",
      content:
        "No Philips air device is added yet.\n\n[Add a device](/_my_redirect/config_flow_start?domain=philips_air_local)",
    });
  });

  it("is generated by the strategy element", async () => {
    const dashboard = await PhilipsAirDashboardStrategy.generate({}, hass());
    expect(dashboard.views).toHaveLength(3);
    expect(PhilipsAirDashboardStrategy.registryDependencies).toEqual([
      "entities",
      "devices",
      "areas",
    ]);
  });
});

describe("entities not known yet", () => {
  it("still find a section and a card", () => {
    const problem = entity({ id: "binary_sensor.y", domain: "binary_sensor" });
    expect(sectionOf(problem)).toBe("controls");
    expect(sectionOf(entity({ domain: "number" }))).toBe("settings");
    expect(sectionOf(entity({}))).toBe("air");
    const t = localizer("en");
    expect(cardFor(entity({}), t)).toEqual({
      type: "tile",
      entity: "sensor.x",
      name: { type: "entity" },
      grid_options: { columns: 6 },
    });
    expect(cardFor(problem, t)).toMatchObject({
      type: "tile",
      entity: "binary_sensor.y",
    });
  });
});

describe("paths", () => {
  it("are plain, and unique", () => {
    const taken = new Set<string>();
    expect(pathFor("Łazienka – nawilżacz", taken)).toBe("lazienka-nawilzacz");
    expect(pathFor("Łazienka nawilżacz", taken)).toBe("lazienka-nawilzacz-2");
    expect(pathFor("Очиститель", taken)).toBe("device");
  });
});

describe("overview", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  const twins = (...areas: (string | undefined)[]) =>
    withTwins(
      hass(),
      areas.map((area, index) => ({ id: `p${String(index + 2)}`, area })),
    );

  it("comes first, with a section per device that leads to its page", () => {
    vi.stubGlobal("location", { pathname: "/philips-air/overview" });
    const view = buildDashboard({}, hass()).views[0];
    expect(view).toMatchObject({
      title: "Przegląd",
      path: "overview",
      type: "sections",
    });
    expect(view?.sections.map((section) => section.cards[0])).toEqual([
      {
        type: "heading",
        heading: "Nawilżacz",
        icon: "mdi:air-humidifier",
        tap_action: { action: "navigate", navigation_path: "/philips-air/nawilzacz" },
        badges: [
          "binary_sensor.humidifier_water_tank",
          "binary_sensor.humidifier_assembly",
          "binary_sensor.humidifier_water_shutdown",
          "binary_sensor.humidifier_filter_cleaning",
        ].map((entity) => ({
          type: "entity",
          entity,
          visibility: [{ condition: "state", entity, state: "on" }],
        })),
      },
      expect.objectContaining({
        heading: "Oczyszczacz",
        icon: "mdi:air-purifier",
        tap_action: { action: "navigate", navigation_path: "/philips-air/oczyszczacz" },
      }),
    ]);
  });

  it("leads to a page relative to the one shown, where its dashboard is not known", () => {
    const heading = buildDashboard({}, hass()).views[0]?.sections[1]?.cards[0];
    expect(heading?.tap_action).toEqual({
      action: "navigate",
      navigation_path: "oczyszczacz",
    });
  });

  it("shows a purifier's control, gauges, climate and filters", () => {
    const [, purifier] = buildDashboard({}, hass()).views[0]?.sections ?? [];
    expect(entities(purifier?.cards.slice(1))).toEqual([
      "fan.purifier",
      "sensor.purifier_pm2_5",
      "sensor.purifier_allergen_index",
      "sensor.purifier_humidity",
      "sensor.purifier_temperature",
      "sensor.purifier_filter_life",
      "sensor.purifier_filter_cleaning",
    ]);
    expect(purifier?.cards[4]).toEqual({
      type: "tile",
      entity: "sensor.purifier_humidity",
      name: { type: "entity" },
      grid_options: { columns: 6 },
    });
  });

  it("shows a humidifier's target in a row, and no filter twice", () => {
    const [humidifier] = buildDashboard({}, hass()).views[0]?.sections ?? [];
    expect(entities(humidifier?.cards.slice(1))).toEqual([
      "humidifier.humidifier",
      "sensor.humidifier_humidity",
      "sensor.humidifier_temperature",
      "sensor.humidifier_filter_cleaning",
    ]);
    expect(humidifier?.cards[1]?.features).toEqual([
      { type: "target-humidity" },
      { type: "humidifier-modes", style: "icons" },
    ]);
  });

  it("tells identical devices apart by their areas", () => {
    const dashboard = buildDashboard({}, twins("salon", "sypialnia"));
    expect(dashboard.views.map((view) => [view.title, view.path])).toEqual([
      ["Przegląd", "overview"],
      ["Nawilżacz", "nawilzacz"],
      ["Oczyszczacz", "oczyszczacz"],
      ["Oczyszczacz · Salon", "oczyszczacz-salon"],
      ["Oczyszczacz · Sypialnia", "oczyszczacz-sypialnia"],
    ]);
    const salon = page(dashboard, "oczyszczacz-salon");
    expect(salon?.header?.card?.content).toBe("## Oczyszczacz\nSalon · AC4220/12");
    expect(dashboard.views[0]?.sections[2]?.cards[0]).toMatchObject({
      heading: "Oczyszczacz · Salon",
      icon: "mdi:sofa",
    });
    // An area without an icon of its own leaves the device's.
    expect(dashboard.views[0]?.sections[3]?.cards[0]?.icon).toBe("mdi:air-purifier");
  });

  it("numbers identical devices in one area, in the order they were added", () => {
    const dashboard = buildDashboard({}, twins("salon", "salon", undefined));
    expect(dashboard.views.map((view) => view.title)).toEqual([
      "Przegląd",
      "Nawilżacz",
      "Oczyszczacz · Salon 1",
      "Oczyszczacz · Salon 2",
      "Oczyszczacz 1",
      "Oczyszczacz 2",
    ]);
    expect(page(dashboard, "oczyszczacz-salon-2")?.header?.card?.content).toBe(
      "## Oczyszczacz 2\nSalon · AC4220/12",
    );
    expect(dashboard.views.map((view) => view.sections[0]?.cards[1]?.entity)).toContain(
      "fan.p4",
    );
  });

  it("keeps a device's name as it is, though the card renders templates", () => {
    const named = hass();
    const purifier = named.devices.p1;
    if (purifier) purifier.name_by_user = "Oczyszczacz {{ 1 + 1 }}";
    const view = buildDashboard({}, named).views[2];
    expect(view?.title).toBe("Oczyszczacz {{ 1 + 1 }}");
    expect(view?.header?.card?.content).toBe(
      "{% raw %}## Oczyszczacz {{ 1 + 1 }}\nAC4220/12{% endraw %}",
    );
  });
});
