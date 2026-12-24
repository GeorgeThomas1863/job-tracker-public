import { TextField } from '../../components/TextField';
import ProfileNumberField from './ProfileNumberField';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';
import styles from './ProfilePage.module.css';

export default function PaySection(props: SectionProps) {
  const { values, setField } = props;
  return (
    <fieldset>
      <legend>Pay</legend>
      <div className={styles.sideBySide}>
        <ProfileNumberField {...props} field="salary_min" />
        <ProfileNumberField {...props} field="salary_target" />
        <TextField
          label={FIELD_LABELS.salary_currency}
          hint="Three-letter code, such as USD, EUR or GBP."
          maxLength={3}
          value={values.salary_currency}
          onChange={(event) => setField('salary_currency', event.target.value.toUpperCase())}
        />
      </div>
    </fieldset>
  );
}
