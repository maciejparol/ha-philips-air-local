import { localizer } from "./localize";
import { PhilipsAirDashboardStrategy, STRATEGY_TYPE } from "./strategy";

const DOCUMENTATION = "https://github.com/maciejparol/ha-philips-air-local";

interface Registry {
  type: string;
  [key: string]: unknown;
}

declare global {
  interface Window {
    customStrategies?: Registry[];
  }
}

const tag = `ll-strategy-dashboard-${STRATEGY_TYPE}`;
if (!customElements.get(tag)) customElements.define(tag, PhilipsAirDashboardStrategy);

// The frontend sets the user's language on <html> before loading extra modules.
const t = localizer(document.documentElement.lang || navigator.language);

window.customStrategies ??= [];
if (!window.customStrategies.some((entry) => entry.type === STRATEGY_TYPE)) {
  window.customStrategies.push({
    type: STRATEGY_TYPE,
    strategyType: "dashboard",
    name: "Philips Air Local",
    description: t("description"),
    documentationURL: DOCUMENTATION,
  });
}

console.info(`Philips Air Local dashboard ${__VERSION__}`);
