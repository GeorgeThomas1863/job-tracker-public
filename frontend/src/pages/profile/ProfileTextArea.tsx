import { PROFILE_TEXT_MAX_LENGTH } from '../../api/types';
import { TextArea } from '../../components/TextArea';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';

export default function ProfileTextArea({
  field,
  hint,
  values,
  setField,
}: SectionProps & { field: 'summary' | 'wants' | 'avoids'; hint: string }) {
  return (
    <TextArea
      label={FIELD_LABELS[field]}
      hint={hint}
      maxLength={PROFILE_TEXT_MAX_LENGTH}
      value={values[field] ?? ''}
      onChange={(event) => setField(field, event.target.value || null)}
    />
  );
}
