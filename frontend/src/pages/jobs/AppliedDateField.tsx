import { TextField } from '../../components/TextField';
import { SaveStatus } from './SaveStatus';
import type { JobDraft } from './useJobDraft';

const LABEL = 'Applied date';

export function AppliedDateField({ appliedDate }: { appliedDate: JobDraft }) {
  return (
    <>
      <TextField
        label={LABEL}
        type="date"
        value={appliedDate.text}
        onChange={(event) => appliedDate.setText(event.target.value)}
        onBlur={appliedDate.save}
      />
      <SaveStatus label={LABEL} draft={appliedDate} />
    </>
  );
}
