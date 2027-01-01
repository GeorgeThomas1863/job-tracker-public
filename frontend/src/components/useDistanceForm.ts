import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { request } from '../api/client';
import { DEFAULT_RADIUS_MILES, type DistanceFields, type Profile } from '../api/types';
import { JOBS_KEY, JOB_KEY, JOB_SUMMARY_KEY } from '../pages/jobs/useJobs';
import {
  CHANGE_PROFILE_KEY,
  profileKey,
  useIsProfileChanging,
  useProfile,
} from '../pages/profile/useProfile';
import { useCurrentUser } from '../session/useCurrentUser';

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
      await Promise.all([
        client.invalidateQueries({ queryKey: [JOBS_KEY] }),
        client.invalidateQueries({ queryKey: [JOB_KEY] }),
        client.invalidateQueries({ queryKey: [JOB_SUMMARY_KEY] }),
      ]);
    },
  });
  const values = draft ?? readDistance(profile.data);
  function change(changes: Partial<DistanceFields>) {
    setDraft({ ...values, ...changes });
    save.reset();
  }
  function submit() {
    if (isChanging || !profile.data) return;
    const zip = values.zip_code?.trim() || null;
    save.mutate({ ...values, zip_code: zip, radius_miles: zip ? values.radius_miles : null });
  }
  return { profile, values, change, submit, save, isChanging };
}

function readDistance(profile: Profile | undefined): DistanceFields {
  return {
    zip_code: profile?.zip_code ?? null,
    radius_miles: profile?.radius_miles ?? DEFAULT_RADIUS_MILES,
    include_remote: profile?.include_remote ?? true,
  };
}
