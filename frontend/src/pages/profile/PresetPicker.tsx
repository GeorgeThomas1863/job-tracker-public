import type { Preset } from '../../api/types';
import styles from './ProfileDialog.module.css';

interface PresetPickerProps {
  presets: readonly Preset[];
  chosenId: number | null;
  onChoose: (presetId: number | null) => void;
}

export default function PresetPicker({ presets, chosenId, onChoose }: PresetPickerProps) {
  return (
    <fieldset className={styles.presets}>
      <legend>Or use a preset</legend>
      <PresetOption
        name="My own answers"
        note="Fill in the form"
        isChosen={chosenId === null}
        onChoose={() => onChoose(null)}
      />
      {presets.map((preset) => (
        <PresetOption
          key={preset.id}
          name={preset.name}
          note={describeCompanies(preset.company_count)}
          isChosen={chosenId === preset.id}
          onChoose={() => onChoose(preset.id)}
        />
      ))}
    </fieldset>
  );
}

interface PresetOptionProps {
  name: string;
  note: string;
  isChosen: boolean;
  onChoose: () => void;
}

function PresetOption({ name, note, isChosen, onChoose }: PresetOptionProps) {
  return (
    <label className={styles.preset}>
      <input type="radio" name="preset" checked={isChosen} onChange={onChoose} />
      <span>
        <b>{name}</b>
        <small>{note}</small>
      </span>
    </label>
  );
}

// A count of 0 means that the preset covers every company.
export function describeCompanies(count: number): string {
  return count === 0 ? 'All companies' : `${count} companies`;
}
