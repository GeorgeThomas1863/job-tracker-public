import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import { request } from '../../api/client';
import type { Profile, ProfileDraftRequest, ProfileFields, RescoreResponse } from '../../api/types';
import { CURRENT_USER_QUERY_KEY } from '../../session/useCurrentUser';
import { toProfileFields, type ProfileValues } from './profileValues';

// Keyed by user, so a second login in the same tab never sees the first user's cached profile.
const profileKey = (userId: string | undefined) => ['profile', userId] as const;

export function useProfile(userId: string | undefined) {
  return useQuery({
    queryKey: profileKey(userId),
    queryFn: ({ signal }) => request<Profile>('/profile', { signal }),
    enabled: Boolean(userId),
  });
}

export function useSaveProfile(userId: string, onSaved: (saved: Profile) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (values: ProfileValues) => saveProfile(values),
    onSuccess(saved) {
      queryClient.setQueryData(profileKey(userId), saved);
      onSaved(saved);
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
  return useMutation({
    mutationFn: () => request<RescoreResponse>('/profile/rescore', { method: 'POST' }),
  });
}

async function saveProfile(values: ProfileValues): Promise<Profile> {
  if (!values.target_titles.length && !values.title_keywords.length) {
    throw new Error('Add at least one target title or title keyword.');
  }
  return request<Profile>('/profile', { method: 'PUT', body: toProfileFields(values) });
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
