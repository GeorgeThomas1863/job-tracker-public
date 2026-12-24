import ProfileNumberField from './ProfileNumberField';
import ProfileTagInput from './ProfileTagInput';
import ProfileTextArea from './ProfileTextArea';
import type { SectionProps } from './useProfileForm';

export default function AboutSection(props: SectionProps) {
  return (
    <fieldset>
      <legend>About you</legend>
      <ProfileTextArea {...props} field="summary" hint="A few sentences about your work so far." />
      <ProfileTagInput
        {...props}
        field="skills"
        hint='For example "patient care", "bookkeeping" or "forklift licence". Press Enter after each.'
      />
      <ProfileNumberField {...props} field="years_experience" />
    </fieldset>
  );
}
