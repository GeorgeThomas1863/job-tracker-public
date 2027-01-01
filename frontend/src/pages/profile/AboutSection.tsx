import { PROFILE_TEXT_MAX_LENGTH } from '../../api/types';
import { TextField } from '../../components/TextField';
import ProfileNumberField from './ProfileNumberField';
import ProfileTagInput from './ProfileTagInput';
import ProfileTextArea from './ProfileTextArea';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

export default function AboutSection(props: SectionProps) {
  const { values, setField } = props;
  return (
    <fieldset className={styles.section}>
      <legend>About you</legend>
      <ProfileTextArea {...props} field="summary" hint="A few sentences about your work so far." />
      <ProfileTagInput
        {...props}
        field="skills"
        hint='For example "patient care", "bookkeeping" or "forklift licence". Press Enter after each.'
      />
      <ProfileNumberField {...props} field="years_experience" />
      <TextField
        label={FIELD_LABELS.home_location}
        hint="Your city or region, used to judge how well a job's location suits you."
        maxLength={PROFILE_TEXT_MAX_LENGTH}
        value={values.home_location ?? ''}
        onChange={(event) => setField('home_location', event.target.value || null)}
      />
    </fieldset>
  );
}
