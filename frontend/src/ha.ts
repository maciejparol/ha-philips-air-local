// The slice of the Home Assistant frontend API the strategy uses.

export const DOMAIN = "philips_air_local";

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
}

/** An enabled entity, as the frontend knows it: disabled ones are left out. */
export interface EntityRegistryDisplayEntry {
  entity_id: string;
  device_id?: string;
  platform?: string;
  translation_key?: string;
  entity_category?: "config" | "diagnostic";
  hidden?: boolean;
}

export interface DeviceRegistryEntry {
  id: string;
  name: string | null;
  name_by_user: string | null;
  model?: string | null;
  model_id?: string | null;
  sw_version?: string | null;
  hw_version?: string | null;
  area_id?: string | null;
}

export interface AreaRegistryEntry {
  area_id: string;
  name: string;
  icon?: string | null;
}

export interface HomeAssistant {
  locale: { language: string };
  states: Record<string, HassEntity | undefined>;
  entities: Record<string, EntityRegistryDisplayEntry | undefined>;
  devices: Record<string, DeviceRegistryEntry | undefined>;
  areas?: Record<string, AreaRegistryEntry | undefined>;
}

export interface LovelaceCardConfig {
  type: string;
  [key: string]: unknown;
}

export interface LovelaceBadgeConfig {
  type: string;
  entity: string;
  [key: string]: unknown;
}

export interface LovelaceSectionConfig {
  type: "grid";
  cards: LovelaceCardConfig[];
}

export interface LovelaceViewHeaderConfig {
  layout?: "start" | "center" | "responsive";
  badges_position?: "top" | "bottom";
  card?: LovelaceCardConfig;
}

export interface LovelaceViewConfig {
  title: string;
  path: string;
  icon?: string;
  type: "sections";
  max_columns?: number;
  dense_section_placement?: boolean;
  header?: LovelaceViewHeaderConfig;
  badges?: LovelaceBadgeConfig[];
  sections: LovelaceSectionConfig[];
}

export interface LovelaceConfig {
  title?: string;
  views: LovelaceViewConfig[];
}
