import { beforeEach, describe, expect, it, vi } from "vitest";

describe("loading the module", () => {
  beforeEach(() => {
    vi.resetModules();
    window.customStrategies = undefined;
    document.documentElement.lang = "pl";
  });

  it("defines the strategy and lists it once among the dashboards to add", async () => {
    vi.spyOn(console, "info").mockImplementation(() => undefined);
    await import("../src/index");
    vi.resetModules();
    await import("../src/index");

    expect(customElements.get("ll-strategy-dashboard-philips-air-local")).toBeDefined();
    expect(window.customStrategies).toEqual([
      {
        type: "philips-air-local",
        strategyType: "dashboard",
        name: "Philips Air Local",
        description:
          "Wszystkie urządzenia Philips w jednym przeglądzie i każde na osobnej stronie: sterowanie, powietrze, filtry, ustawienia i diagnostyka.",
        documentationURL: "https://github.com/maciejparol/ha-philips-air-local",
      },
    ]);
  });
});
