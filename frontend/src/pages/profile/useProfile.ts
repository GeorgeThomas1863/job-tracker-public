import {
  useIsMutating,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query';
import { request } from '../../api/client';
import type {
  Preset,
  Profile,
  ProfileDraftRequest,
  ProfileFields,
  RescoreResponse,
} from '../../api/types';
import { refreshJobs } from '../jobs/useJobs';
import { CURRENT_USER_QUERY_KEY } from '../../session/useCurrentUser';
import { toProfileFields, type ProfileValues } from './profileValues';

// Keyed by user, so a second login in the same tab never sees the first user's cached profile.
export const CHANGE_PROFILE_KEY = ['change-profile'];
export const PRESETS_KEY = ['presets'];
export const profileKey = (userId: string | undefined) => ['profile', userId] as const;

export function useProfile(userId: string | undefined) {
  return useQuery({
    queryKey: profileKey(userId),
    queryFn: ({ signal }) => request<Profile>('/profile', { signal }),
    enabled: Boolean(userId),
  });
}

export function usePresets() {
  return useQuery({
    queryKey: PRESETS_KEY,
    queryFn: ({ signal }) => request<Preset[]>('/presets', { signal }),
  });
}

// Saving the distance and the profile must not overlap, or the one that finishes last undoes the other.
export function useIsProfileChanging(): boolean {
  return useIsMutating({ mutationKey: CHANGE_PROFILE_KEY }) > 0;
}

interface ProfileSave {
  values: ProfileValues;
  presetId: number | null;
}

export function useSaveProfile(userId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationKey: CHANGE_PROFILE_KEY,
    mutationFn: ({ values, presetId }: ProfileSave) =>
      request<Profile>('/profile', {
        method: 'PUT',
        body: { ...toProfileFields(values), preset_id: presetId },
      }),
    onSuccess(saved) {
      queryClient.setQueryData(profileKey(userId), saved);
      return queryClient.invalidateQueries({ queryKey: CURRENT_USER_QUERY_KEY });
    },
  });
}

export function useDraftProfile(userId: string, onDraft: (draft: ProfileFields) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (resume: ProfileDraftRequest) =>
      request<ProfileFields>('/profile/draft', { method: 'POST', body: buildDraftBody(resume) }),
    onSuccess(draft) {
      onDraft(draft);
      storeHasResume(queryClient, userId, true);
    },
  });
}

export function useDeleteResume(userId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<void>('/profile/resume', { method: 'DELETE' }),
    onSuccess: () => storeHasResume(queryClient, userId, false),
  });
}

export function useRescore() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<RescoreResponse>('/profile/rescore', { method: 'POST' }),
    onSuccess: () => refreshJobs(queryClient),
  });
}

export function requireTitle(values: ProfileValues) {
  if (!values.target_titles.length && !values.title_keywords.length) {
    throw new Error('Add at least one target title or title keyword.');
  }
}

function buildDraftBody(resume: ProfileDraftRequest): FormData {
  const body = new FormData();
  if (resume.file) body.set('file', resume.file);
  else body.set('text', resume.text);
  return body;
}

function storeHasResume(queryClient: QueryClient, userId: string, hasResume: boolean) {
  queryClient.setQueryData<Profile>(
    profileKey(userId),
    (profile) => profile && { ...profile, has_resume: hasResume },
  );
}
