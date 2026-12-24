import { useState } from 'react';
import type { JobUpdate } from '../../api/types';
import { useUpdateJob } from './useJobs';

export type JobDraft = ReturnType<typeof useJobDraft>;

export function useJobDraft(id: number, saved: string, makeChange: (text: string) => JobUpdate) {
  const update = useUpdateJob(id);
  const [draft, setDraft] = useState<string | null>(null);
  const [failedText, setFailedText] = useState<string | null>(null);
  const text = draft ?? saved;
  const isUnsaved = text !== saved;

  function save() {
    if (!isUnsaved) return;
    update.mutate(makeChange(text), {
      // Text typed while the save ran stays.
      onSuccess: () => setDraft((current) => (current === text ? null : current)),
      onError: () => setFailedText(text),
    });
  }

  return {
    text,
    setText: setDraft,
    save,
    isUnsaved,
    saveFailed: isUnsaved && update.isError && failedText === text,
    isSaving: update.isPending,
    isSaved: update.isSuccess,
    error: update.error,
  };
}
