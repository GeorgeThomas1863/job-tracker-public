import ProfileTagInput from './ProfileTagInput';
import SeniorityChoices from './SeniorityChoices';
import type { SectionProps } from './useProfileForm';

export default function TargetSection(props: SectionProps) {
  return (
    <fieldset>
      <legend>Jobs you want</legend>
      <ProfileTagInput
        {...props}
        field="target_titles"
        hint='For example "Registered Nurse", "Staff Accountant" or "Electrician". Press Enter after each.'
      />
      <ProfileTagInput
        {...props}
        field="title_keywords"
        hint='Words that can appear in a job title, such as "nurse", "payroll" or "warehouse".'
      />
      <ProfileTagInput
        {...props}
        field="excluded_title_words"
        hint='Jobs with these words in the title are left out, such as "intern" or "travel".'
      />
      <SeniorityChoices
        chosen={props.values.seniority_levels}
        onChange={(levels) => props.setField('seniority_levels', levels)}
      />
    </fieldset>
  );
}
