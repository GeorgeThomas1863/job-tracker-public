import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import type { Preset, Profile, ProfileFields, User } from '../../api/types';
import type { DistanceDraft } from '../../components/useDistanceForm';
import { refreshJobs } from '../jobs/useJobs';
import { readProfileValues } from './profileValues';
import { requireTitle, useChoosePreset, useSaveProfile } from './useProfile';
import { useProfileForm } from './useProfileForm';

const LOSES_ANSWERS = 'Replace your own profile with this preset? Your answers will be lost.';
const LOSES_CHANGES = 'Switch to this preset? Your unsaved changes will be lost.';

interface ProfileEditorOptions {
  user: User;
  profile: Profile;
  presets: readonly Preset[];
  distance: DistanceDraft;
  onSaved: (startsScoring: boolean) => void;
}

// Three ways to save: the user's own answers, a switch to a preset as it is, or an edit of the shared preset.
export function useProfileEditor({
  user,
  profile,
  presets,
  distance,
  onSaved,
}: ProfileEditorOptions) {
  const client = useQueryClient();
  const form = useProfileForm(profile);
  const [presetId, setPresetId] = useState(profile.preset_id);
  const preset = presets.find((candidate) => candidate.id === presetId);
  const hasNewSource = presetId !== profile.preset_id;
  const isSwitching = preset !== undefined && hasNewSource;
  const editsPreset = preset !== undefined && !hasNewSource;
  const savesForm = !isSwitching && (form.isDirty || hasNewSource || !profile.confirmed_at);
  const saveProfile = useSaveProfile(
    user.id,
    editsPreset ? { presetId: preset.id, profileVersion: form.version } : null,
  );
  const switchPreset = useChoosePreset(user.id);

  const save = useMutation({
    async mutationFn() {
      // Before anything is sent, so a refused form does not leave only the distance saved.
      if (savesForm) requireTitle(form.values);
      const isMoved = distance.isDirty;
      // First, because a preset that needs a zip code is refused without one.
      if (isMoved) await distance.saveNow();
      if (isSwitching) await switchPreset.mutateAsync(preset.id);
      if (savesForm) await saveProfile.mutateAsync(form.values);
      return isMoved || isSwitching || !profile.confirmed_at;
    },
    async onSuccess(startsScoring) {
      await refreshJobs(client);
      onSaved(startsScoring);
    },
  });

  function submit() {
    const loss = isSwitching ? describeLoss() : null;
    if (loss && !window.confirm(loss)) return;
    save.mutate();
  }

  function describeLoss(): string | null {
    if (profile.confirmed_at && profile.preset_id === null) return LOSES_ANSWERS;
    return form.isDirty ? LOSES_CHANGES : null;
  }

  function applyDraft(draft: ProfileFields) {
    setPresetId(null);
    form.applyDraft(draft);
  }

  return {
    values: isSwitching ? readProfileValues(preset) : form.values,
    setField: form.setField,
    filled: form.filled,
    applyDraft,
    presetId,
    preset,
    choosePreset: setPresetId,
    isSwitching,
    isDirty: form.isDirty || hasNewSource || distance.isDirty,
    save,
    submit,
  };
}
