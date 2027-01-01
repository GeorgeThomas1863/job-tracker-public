import { useEffect } from 'react';
import { useBlocker } from 'react-router';
import { useReloadWarning } from '../../hooks/useReloadWarning';
import type { JobDraft } from './useJobDraft';

// Takes every draft at once, because the router allows only one blocker.
export function useSaveBeforeLeaving(drafts: JobDraft[]) {
  const unsaved: JobDraft[] = [];
  const unsent: JobDraft[] = [];
  for (const draft of drafts) {
    if (draft.isUnsaved) unsaved.push(draft);
    if (draft.isUnsaved && !draft.saveFailed) unsent.push(draft);
  }
  // A failed save stops the user once. Leaving again discards the edit.
  const blocker = useBlocker(unsent.length > 0);
  useReloadWarning(unsaved.length > 0);
  useEffect(() => {
    if (blocker.state !== 'blocked') return;
    if (unsent.length > 0) saveIdleDrafts(unsent);
    else if (unsaved.length > 0) blocker.reset();
    else blocker.proceed();
  });
  return blocker.state;
}

function saveIdleDrafts(drafts: JobDraft[]) {
  for (const draft of drafts) {
    if (!draft.isSaving) draft.save();
  }
}
