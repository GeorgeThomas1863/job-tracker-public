import { TextField, type TextFieldProps } from '../../components/TextField';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';
import styles from './ProfilePage.module.css';

type NumberFieldName = 'years_experience' | 'salary_min' | 'salary_target' | 'max_posting_age_days';

type ProfileNumberFieldProps = SectionProps &
  Pick<TextFieldProps, 'hint' | 'min' | 'max'> & { field: NumberFieldName };

export default function ProfileNumberField({
  field,
  values,
  setField,
  min = 0,
  ...props
}: ProfileNumberFieldProps) {
  return (
    <TextField
      {...props}
      className={styles.short}
      label={FIELD_LABELS[field]}
      type="number"
      min={min}
      step={1}
      value={values[field] ?? ''}
      onChange={(event) =>
        setField(field, event.target.value === '' ? null : Number(event.target.value))
      }
    />
  );
}
