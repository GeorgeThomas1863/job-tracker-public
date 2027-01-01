import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { request } from '../api/client';
import { DEFAULT_RADIUS_MILES, type DistanceFields, type Profile } from '../api/types';
import { refreshJobs } from '../pages/jobs/useJobs';
import {
  CHANGE_PROFILE_KEY,
  profileKey,
  useIsProfileChanging,
  useProfile,
} from '../pages/profile/useProfile';
import { useCurrentUser } from '../session/useCurrentUser';

export type DistanceDraft = ReturnType<typeof useDistanceForm>;

export function useDistanceForm() {
  const { data: user } = useCurrentUser();
  const profile = useProfile(user?.id);
  const [draft, setDraft] = useState<DistanceFields | null>(null);
  const client = useQueryClient();
  const isChanging = useIsProfileChanging();
  const save = useMutation({
    mutationKey: CHANGE_PROFILE_KEY,
    mutationFn: (fields: DistanceFields) =>
      request<Profile>('/profile/distance', { method: 'PUT', body: fields }),
    async onSuccess(saved) {
      client.setQueryData(profileKey(user?.id), saved);
      setDraft(null);
      await refreshJobs(client);
    },
  });
  const values = draft ?? readDistance(profile.data);
  function change(changes: Partial<DistanceFields>) {
    setDraft({ ...values, ...changes });
    save.reset();
  }
  function submit() {
    if (isChanging || !profile.data) return;
    save.mutate(pairDistance(values));
  }
  return {
    profile,
    values,
    change,
    submit,
    save,
    isChanging,
    isDirty: draft !== null,
    saveNow: () => save.mutateAsync(pairDistance(values)),
  };
}

// The server takes a zip code and miles together or not at all.
function pairDistance(values: DistanceFields): DistanceFields {
  const zip = values.zip_code?.trim() || null;
  return { ...values, zip_code: zip, radius_miles: zip ? values.radius_miles : null };
}

function readDistance(profile: Profile | undefined): DistanceFields {
  return {
    zip_code: profile?.zip_code ?? null,
    radius_miles: profile?.radius_miles ?? DEFAULT_RADIUS_MILES,
    include_remote: profile?.include_remote ?? true,
  };
}
