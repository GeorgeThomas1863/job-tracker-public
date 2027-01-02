import type { Preset, Profile } from '../../api/types';
import { DEFAULTED_FIELDS } from './mergeDraft';
import { readProfileValues, type ProfileField, type ProfileValues } from './profileValues';

export interface ProfileSettings {
  values: ProfileValues;
  startPresetId: number | null;
  usesPresetCompanies: boolean;
  touched: ReadonlySet<ProfileField>;
  // What the last resume filled in.
  filled: ProfileField[] | null;
}

export function readProfileSettings(profile: Profile): ProfileSettings {
  return {
    values: readProfileValues(profile),
    startPresetId: profile.preset_id,
    usesPresetCompanies: true,
    // Confirming the form counts as choosing its defaults.
    touched: new Set(profile.confirmed_at ? DEFAULTED_FIELDS.keys() : []),
    filled: null,
  };
}

export function copyPresetSettings(preset: Preset): ProfileSettings {
  return {
    values: readProfileValues(preset),
    startPresetId: preset.id,
    usesPresetCompanies: true,
    touched: new Set(DEFAULTED_FIELDS.keys()),
    filled: null,
  };
}

export function findStartPreset(
  settings: ProfileSettings,
  presets: readonly Preset[],
): Preset | undefined {
  return presets.find((preset) => preset.id === settings.startPresetId);
}

export function isUntouchedPreset(settings: ProfileSettings, presets: readonly Preset[]): boolean {
  const preset = findStartPreset(settings, presets);
  return preset !== undefined && hasSameAnswers(settings, copyPresetSettings(preset));
}

export function hasSameAnswers(first: ProfileSettings, second: ProfileSettings): boolean {
  return (
    readSavedPresetId(first) === readSavedPresetId(second) &&
    JSON.stringify(first.values) === JSON.stringify(second.values)
  );
}

// A saved preset id limits the search to that preset's companies, so searching all saves none.
export function readSavedPresetId(settings: ProfileSettings): number | null {
  return settings.usesPresetCompanies ? settings.startPresetId : null;
}
