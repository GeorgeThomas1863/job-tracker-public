import { FormError } from '../../components/FormError';
import type { JobDraft } from './useJobDraft';

export function SaveStatus({ label, draft }: { label: string; draft: JobDraft }) {
  const discardHint = draft.saveFailed ? '. Close again to discard the change.' : '';
  return (
    <>
      {draft.isSaving && <p role="status">Saving…</p>}
      {draft.isSaved && <p role="status">Saved</p>}
      <FormError
        error={draft.error && `${label} not saved: ${draft.error.message}${discardHint}`}
      />
    </>
  );
}
