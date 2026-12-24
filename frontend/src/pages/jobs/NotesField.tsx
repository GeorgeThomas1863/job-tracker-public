import { TextArea } from '../../components/TextArea';
import { SaveStatus } from './SaveStatus';
import type { JobDraft } from './useJobDraft';

const LABEL = 'Notes';

export function NotesField({ notes }: { notes: JobDraft }) {
  return (
    <div>
      <TextArea
        label={LABEL}
        value={notes.text}
        onChange={(event) => notes.setText(event.target.value)}
        onBlur={notes.save}
      />
      <SaveStatus label={LABEL} draft={notes} />
    </div>
  );
}
