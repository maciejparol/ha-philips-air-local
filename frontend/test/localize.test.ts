import { describe, expect, it } from "vitest";
import { languages, localizer } from "../src/localize";
import translations from "../src/translations.json";

describe("texts", () => {
  it("come in the user's language, by its region-less code too", () => {
    expect(localizer("pl")("settings")).toBe("Ustawienia");
    expect(localizer("de-AT")("settings")).toBe("Einstellungen");
    expect(localizer("sr-Latn")("settings")).toBe("Podešavanja");
    expect(localizer("sr")("settings")).toBe("Подешавања");
  });

  it("fall back to English", () => {
    expect(localizer("ja")("settings")).toBe("Settings");
    expect(localizer(undefined)("settings")).toBe("Settings");
  });

  it("are complete in every language", () => {
    const keys = Object.keys(translations.en).sort();
    expect(languages()).toHaveLength(41);
    for (const language of languages()) {
      const texts = (translations as Record<string, Record<string, string>>)[language];
      expect(Object.keys(texts ?? {}).sort(), language).toEqual(keys);
      for (const text of Object.values(texts ?? {})) expect(text.trim()).not.toBe("");
    }
  });
});
