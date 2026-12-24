import { MAX_POSTING_AGE_DAYS } from '../../api/types';
import ProfileNumberField from './ProfileNumberField';
import ProfileTagInput from './ProfileTagInput';
import ProfileTextArea from './ProfileTextArea';
import type { SectionProps } from './useProfileForm';

export default function PreferencesSection(props: SectionProps) {
  return (
    <fieldset>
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
      <ProfileTagInput {...props} field="preferred_industries" />
      <ProfileTagInput {...props} field="avoided_companies" />
      <ProfileNumberField
        {...props}
        field="max_posting_age_days"
        hint="Older postings are left out."
        min={1}
        max={MAX_POSTING_AGE_DAYS}
      />
    </fieldset>
  );
}
