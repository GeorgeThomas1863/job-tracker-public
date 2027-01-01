import { MAX_POSTING_AGE_DAYS } from '../../api/types';
import { Checkbox } from '../../components/Checkbox';
import { TextField } from '../../components/TextField';
import ProfileNumberField from './ProfileNumberField';
import ProfileTagInput from './ProfileTagInput';
import ProfileTextArea from './ProfileTextArea';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

export default function PreferencesSection(props: SectionProps) {
  const { values, setField } = props;
  return (
    <fieldset className={styles.section}>
      <legend>Preferences</legend>
      <ProfileTextArea
        {...props}
        field="wants"
        hint='For example "day shifts", "work with clients" or "a four-day week".'
      />
      <ProfileTextArea
        {...props}
        field="avoids"
        hint='For example "night shifts", "cold calling" or "heavy travel".'
      />
      <ProfileTagInput
        {...props}
        field="excluded_title_words"
        hint='Jobs with these words in the title are left out, such as "intern" or "travel".'
      />
      <ProfileTagInput {...props} field="preferred_industries" />
      <ProfileTagInput {...props} field="avoided_companies" />
      <Checkbox
        label={FIELD_LABELS.remote_only}
        checked={values.remote_only}
        onChange={(event) => setField('remote_only', event.target.checked)}
      />
      <div className={styles.row}>
        <ProfileNumberField {...props} field="salary_target" />
        <TextField
          label={FIELD_LABELS.salary_currency}
          hint="Three-letter code, such as USD, EUR or GBP."
          maxLength={3}
          value={values.salary_currency}
          onChange={(event) => setField('salary_currency', event.target.value.toUpperCase())}
        />
        <ProfileNumberField
          {...props}
          field="max_posting_age_days"
          hint="Older postings are left out."
          min={1}
          max={MAX_POSTING_AGE_DAYS}
        />
      </div>
    </fieldset>
  );
}
