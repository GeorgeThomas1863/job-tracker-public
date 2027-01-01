import { useState, type DragEvent } from 'react';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { TextArea } from '../../components/TextArea';
import DeleteResume from './DeleteResume';
import { FIELD_LABELS, type ProfileField } from './profileValues';
import ResumeIcon from './ResumeIcon';
import type { useDraftProfile } from './useProfile';
import styles from './ProfileDialog.module.css';

interface ResumeFillProps {
  userId: string;
  hasResume: boolean;
  filled: ProfileField[] | null;
  draft: ReturnType<typeof useDraftProfile>;
}

export default function ResumeFill({ userId, hasResume, filled, draft }: ResumeFillProps) {
  const [text, setText] = useState('');

  function readFile(files: FileList | null) {
    const file = files?.[0];
    if (file && !draft.isPending) draft.mutate({ file });
  }
  function readDroppedFile(event: DragEvent) {
    event.preventDefault();
    readFile(event.dataTransfer.files);
  }

  return (
    <div>
      <div
        className={styles.drop}
        // Without this the browser opens the dropped file instead.
        onDragOver={(event) => event.preventDefault()}
        onDrop={readDroppedFile}
      >
        <ResumeIcon />
        <b>{draft.isPending ? 'Reading your resume…' : 'Drop your resume here'}</b>
        <span>PDF or DOCX, up to 5 MB</span>
        <label className={styles.file}>
          Choose File
          <input
            type="file"
            aria-label="Resume file"
            accept=".pdf,.docx"
            disabled={draft.isPending}
            onChange={(event) => readFile(event.target.files)}
          />
        </label>
      </div>
      <FormError error={draft.error} />
      {filled && <Notice tone="success">{describeFilled(filled)}</Notice>}
      <details className={styles.paste}>
        <summary>Paste resume text instead</summary>
        <TextArea
          label="Resume text"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Button
          variant="secondary"
          busy={draft.isPending}
          disabled={!text.trim()}
          onClick={() => draft.mutate({ text })}
        >
          Fill In Form
        </Button>
      </details>
      <p className={styles.privacy}>
        We send your resume text and profile to Anthropic to fill in the form and score jobs. We do
        not keep the file.
      </p>
      {hasResume && <DeleteResume userId={userId} />}
    </div>
  );
}

function describeFilled(filled: ProfileField[]): string {
  if (!filled.length)
    return 'Nothing was filled in. The resume added nothing to your empty fields.';
  const labels: string[] = [];
  for (const field of filled) labels.push(FIELD_LABELS[field]);
  return `Filled in: ${labels.join(', ')}. Check them, then save.`;
}
