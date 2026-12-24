import { useState } from 'react';
import type { ProfileDraftRequest, ProfileFields } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { TextArea } from '../../components/TextArea';
import { TextField } from '../../components/TextField';
import DeleteResume from './DeleteResume';
import { FIELD_LABELS, type ProfileField } from './profileValues';
import { useDraftProfile } from './useProfile';
import styles from './ProfilePage.module.css';

interface ResumeFillProps {
  userId: string;
  isVerified: boolean;
  hasResume: boolean;
  filled: ProfileField[] | null;
  onDraft: (draft: ProfileFields) => void;
}

export default function ResumeFill({
  userId,
  isVerified,
  hasResume,
  filled,
  onDraft,
}: ResumeFillProps) {
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState('');
  const draft = useDraftProfile(userId, onDraft);
  const resume: ProfileDraftRequest | null = file ? { file } : text.trim() ? { text } : null;
  return (
    <details className={styles.resume}>
      <summary>Fill in from a resume (optional)</summary>
      <div className={styles.resumeBody}>
        <p>
          Your resume text and profile are sent to Anthropic for drafting and scoring. The file
          itself is not kept.
        </p>
        {!isVerified && (
          <Notice tone="warning">
            Verify your email first to fill in from a resume. You can still fill in and save the
            form.
          </Notice>
        )}
        <fieldset disabled={!isVerified || draft.isPending}>
          <TextField
            label="Resume file (PDF or DOCX, up to 5 MB)"
            type="file"
            accept=".pdf,.docx"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <TextArea
            label="Or paste resume text"
            rows={3}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <Button
            variant="secondary"
            busy={draft.isPending}
            disabled={!resume}
            onClick={() => resume && draft.mutate(resume)}
          >
            Fill in empty fields
          </Button>
        </fieldset>
        <FormError error={draft.error} />
        {filled && <Notice tone="success">{describeFilled(filled)}</Notice>}
        {hasResume && <DeleteResume userId={userId} />}
      </div>
    </details>
  );
}

function describeFilled(filled: ProfileField[]): string {
  if (!filled.length)
    return 'Nothing was filled in. The resume added nothing to your empty fields.';
  const labels: string[] = [];
  for (const field of filled) labels.push(FIELD_LABELS[field]);
  return `Filled in: ${labels.join(', ')}. Check them, then save.`;
}
