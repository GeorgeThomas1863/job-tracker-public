import { TagInput } from '../../components/TagInput';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';

type TagFieldName =
  | 'target_titles'
  | 'title_keywords'
  | 'excluded_title_words'
  | 'skills'
  | 'preferred_industries'
  | 'avoided_companies';

export default function ProfileTagInput({
  field,
  hint,
  values,
  setField,
}: SectionProps & { field: TagFieldName; hint?: string }) {
  return (
    <TagInput
      label={FIELD_LABELS[field]}
      hint={hint}
      value={values[field]}
      onChange={(words) => setField(field, words)}
    />
  );
}
