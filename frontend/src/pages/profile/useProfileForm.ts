import { useState } from 'react';
import type { Preset, Profile, ProfileFields } from '../../api/types';
import { mergeDraft } from './mergeDraft';
import {
  copyPresetSettings,
  findStartPreset,
  hasSameAnswers,
  isUntouchedPreset,
  readProfileSettings,
  readSavedPresetId,
  type ProfileSettings,
} from './profileSettings';
import type { ProfileField, ProfileValues } from './profileValues';

interface FormState {
  version: number;
  loaded: ProfileSettings;
  current: ProfileSettings;
  // The user's own settings that each chosen preset replaced, newest last.
  replaced: readonly ProfileSettings[];
}

type SetProfileField = <Field extends ProfileField>(
  field: Field,
  value: ProfileValues[Field],
) => void;

export interface SectionProps {
  values: ProfileValues;
  setField: SetProfileField;
}

export function useProfileForm(profile: Profile, presets: readonly Preset[]) {
  const [form, setForm] = useState(() => createFormState(profile));
  const { loaded, current, replaced } = form;
  const isDirty = !hasSameAnswers(current, loaded);
  // Shows what the user saved in another tab. Unsaved changes stay.
  if (!isDirty && profile.version > form.version) setForm(createFormState(profile));

  const setField: SetProfileField = (field, value) =>
    setForm((previous) => ({
      ...previous,
      current: {
        ...previous.current,
        values: { ...previous.current.values, [field]: value },
        touched: new Set(previous.current.touched).add(field),
      },
    }));

  // Updates from the previous state, so text typed while the draft was loading is kept.
  const applyDraft = (draft: ProfileFields) =>
    setForm((previous) => {
      const { values, touched } = previous.current;
      return {
        ...previous,
        current: { ...previous.current, ...mergeDraft(values, draft, touched) },
      };
    });

  const choosePreset = (preset: Preset) =>
    setForm((previous) => ({
      ...previous,
      current: copyPresetSettings(preset),
      replaced: isUntouchedPreset(previous.current, presets)
        ? previous.replaced
        : [...previous.replaced, previous.current],
    }));

  const restoreReplaced = () =>
    setForm((previous) => ({
      ...previous,
      current: previous.replaced.at(-1) ?? previous.current,
      replaced: previous.replaced.slice(0, -1),
    }));

  const setUsesPresetCompanies = (usesPresetCompanies: boolean) =>
    setForm((previous) => ({ ...previous, current: { ...previous.current, usesPresetCompanies } }));

  return {
    values: current.values,
    filled: current.filled,
    startPreset: findStartPreset(current, presets),
    isUntouchedPreset: isUntouchedPreset(current, presets),
    usesPresetCompanies: current.usesPresetCompanies,
    savedPresetId: readSavedPresetId(current),
    isDirty,
    canRestore: replaced.length > 0,
    losesAnswers: profile.confirmed_at
      ? isDirty && replaced.length > 0
      : hasOtherAnswers(replaced, loaded),
    setField,
    applyDraft,
    choosePreset,
    restoreReplaced,
    setUsesPresetCompanies,
  };
}

function createFormState(profile: Profile): FormState {
  const settings = readProfileSettings(profile);
  return { version: profile.version, loaded: settings, current: settings, replaced: [] };
}

function hasOtherAnswers(replaced: readonly ProfileSettings[], loaded: ProfileSettings): boolean {
  for (const settings of replaced) if (!hasSameAnswers(settings, loaded)) return true;
  return false;
}
