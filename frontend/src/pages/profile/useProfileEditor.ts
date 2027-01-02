import { useMutation, useQueryClient } from '@tanstack/react-query';
import type { Preset, Profile, User } from '../../api/types';
import type { DistanceDraft } from '../../components/useDistanceForm';
import { refreshJobs } from '../jobs/useJobs';
import { requireTitle, useSaveProfile } from './useProfile';
import { useProfileForm } from './useProfileForm';

const LOSES_ANSWERS = 'Replace your own settings with these? Your current answers will be lost.';

interface ProfileEditorOptions {
  user: User;
  profile: Profile;
  presets: readonly Preset[];
  distance: DistanceDraft;
  onSaved: (startsScoring: boolean) => void;
}

export function useProfileEditor({
  user,
  profile,
  presets,
  distance,
  onSaved,
}: ProfileEditorOptions) {
  const client = useQueryClient();
  const form = useProfileForm(profile, presets);
  const saveProfile = useSaveProfile(user.id);

  const save = useMutation({
    async mutationFn() {
      const savesForm = form.isDirty || !profile.confirmed_at;
      // Before anything is sent, so a refused form does not leave only the distance saved.
      if (savesForm) requireTitle(form.values);
      const isMoved = distance.isDirty;
      // First, because a preset that needs a zip code is refused without one.
      if (isMoved) await distance.saveNow();
      if (savesForm)
        await saveProfile.mutateAsync({ values: form.values, presetId: form.savedPresetId });
      return isMoved || form.savedPresetId !== profile.preset_id || !profile.confirmed_at;
    },
    async onSuccess(startsScoring) {
      await refreshJobs(client);
      onSaved(startsScoring);
    },
  });

  function submit() {
    if (form.losesAnswers && !window.confirm(LOSES_ANSWERS)) return;
    save.mutate();
  }

  return { form, isDirty: form.isDirty || distance.isDirty, save, submit };
}
