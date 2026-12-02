import translations from "./translations.json";

export type Key = keyof typeof translations.en;
export type Localize = (key: Key) => string;

const LANGUAGES: Partial<Record<string, Record<Key, string>>> = translations;

/**
 * Texts in the user's language: an exact match such as "sr-Latn" first, then
 * the language without its region ("de-AT" as German), English otherwise.
 */
export const localizer = (language: string | undefined): Localize => {
  const tag = language ?? "en";
  const strings =
    LANGUAGES[tag] ?? LANGUAGES[tag.split("-")[0] ?? ""] ?? translations.en;
  return (key) => strings[key];
};

export const languages = (): string[] => Object.keys(translations);
