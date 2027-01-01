import type { CompanyQuery, Preset } from '../../api/types';

// The companies on one preset, or the ones not on it.
export interface PresetView {
  preset: Preset;
  isListed: boolean;
}

export function readPresetView(
  query: CompanyQuery,
  presets: readonly Preset[],
): PresetView | undefined {
  const preset = presets.find((candidate) => candidate.id === query.preset_id);
  return preset && { preset, isListed: query.on_preset ?? true };
}
