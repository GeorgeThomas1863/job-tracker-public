import { SENIORITY_LABELS } from '../../api/labels';
import { SENIORITY_LEVELS, type SeniorityLevel } from '../../api/types';
import { Checkbox } from '../../components/Checkbox';
import { FIELD_LABELS } from './profileValues';
import styles from './ProfileDialog.module.css';

interface SeniorityChoicesProps {
  chosen: readonly SeniorityLevel[];
  onChange: (levels: SeniorityLevel[]) => void;
}

export default function SeniorityChoices({ chosen, onChange }: SeniorityChoicesProps) {
  return (
    <fieldset className={styles.choices}>
      <legend>{FIELD_LABELS.seniority_levels}</legend>
      {SENIORITY_LEVELS.map((level) => (
        <Checkbox
          key={level}
          label={SENIORITY_LABELS[level]}
          checked={chosen.includes(level)}
          onChange={(event) => onChange(toggleLevel(chosen, level, event.target.checked))}
        />
      ))}
    </fieldset>
  );
}

function toggleLevel(
  chosen: readonly SeniorityLevel[],
  toggled: SeniorityLevel,
  isChecked: boolean,
): SeniorityLevel[] {
  const levels: SeniorityLevel[] = [];
  for (const level of SENIORITY_LEVELS) {
    if (level === toggled ? isChecked : chosen.includes(level)) levels.push(level);
  }
  return levels;
}
