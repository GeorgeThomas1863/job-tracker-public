import { useState } from 'react';
import type { Profile, ProfileFields } from '../../api/types';
import { DEFAULTED_FIELDS, mergeDraft } from './mergeDraft';
import { readProfileValues, type ProfileField, type ProfileValues } from './profileValues';

interface FormState {
  version: number;
  values: ProfileValues;
  savedValues: ProfileValues;
  touched: ReadonlySet<ProfileField>;
  filled: ProfileField[] | null;
}

type SetProfileField = <Field extends ProfileField>(
  field: Field,
  value: ProfileValues[Field],
) => void;

export interface SectionProps {
  values: ProfileValues;
  setField: SetProfileField;
}

export function useProfileForm(profile: Profile) {
  const [form, setForm] = useState(() => createFormState(profile));
  const isDirty = JSON.stringify(form.values) !== JSON.stringify(form.savedValues);
  // Shows another user's edit of the preset. Unsaved changes stay, and the server rejects their save.
  if (!isDirty && profile.version > form.version) setForm(createFormState(profile));
  const setField: SetProfileField = (field, value) =>
    setForm((previous) => ({
      ...previous,
      values: { ...previous.values, [field]: value },
      touched: new Set(previous.touched).add(field),
    }));
  // Updates from the previous state, so text typed while the draft was loading is kept.
  const applyDraft = (draft: ProfileFields) =>
    setForm((previous) => {
      const { values, filled } = mergeDraft(previous.values, draft, previous.touched);
      return { ...previous, values, filled };
    });
  const markSaved = (saved: Profile) => setForm(createFormState(saved));
  return {
    values: form.values,
    filled: form.filled,
    version: form.version,
    isDirty,
    setField,
    applyDraft,
    markSaved,
  };
}

function createFormState(profile: Profile): FormState {
  const values = readProfileValues(profile);
  // Confirming the form counts as choosing its defaults.
  const touched = new Set(profile.confirmed_at ? DEFAULTED_FIELDS.keys() : []);
  return { version: profile.version, values, savedValues: values, touched, filled: null };
}
