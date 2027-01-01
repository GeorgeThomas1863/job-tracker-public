import ProfileTagInput from './ProfileTagInput';
import SeniorityChoices from './SeniorityChoices';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

export default function TargetSection(props: SectionProps) {
  return (
    <fieldset className={styles.section}>
      <legend>Your work</legend>
      <ProfileTagInput
        {...props}
        field="target_titles"
        isRequired
        hint='For example "Registered Nurse", "Staff Accountant" or "Electrician". Press Enter after each.'
      />
      <ProfileTagInput
        {...props}
        field="title_keywords"
        isRequired
        hint='Words that can appear in a job title, such as "nurse", "payroll" or "warehouse".'
      />
      <SeniorityChoices
        chosen={props.values.seniority_levels}
        onChange={(levels) => props.setField('seniority_levels', levels)}
      />
    </fieldset>
  );
}
