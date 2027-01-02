import type { Preset } from '../../api/types';
import { Button } from '../../components/Button';
import styles from './ProfileDialog.module.css';

interface PresetPickerProps {
  presets: readonly Preset[];
  // The preset the form matches exactly, if any.
  chosen: Preset | undefined;
  canRestore: boolean;
  onChoose: (preset: Preset) => void;
  onRestore: () => void;
}

export default function PresetPicker({
  presets,
  chosen,
  canRestore,
  onChoose,
  onRestore,
}: PresetPickerProps) {
  const hasOwnSettings = !chosen || canRestore;
  return (
    <fieldset className={styles.presets}>
      <legend>Or start from a preset</legend>
      <PresetOption
        name="My settings"
        note={hasOwnSettings ? 'Your own answers' : 'Change any answer to make it yours'}
        isChosen={!chosen}
        isDisabled={!hasOwnSettings}
        onChoose={onRestore}
      />
      {presets.map((preset) => (
        <PresetOption
          key={preset.id}
          name={preset.name}
          note={describeCompanies(preset.company_count)}
          isChosen={chosen?.id === preset.id}
          onChoose={() => onChoose(preset)}
        />
      ))}
      {/* My settings is already marked here, so clicking it would do nothing. */}
      {!chosen && canRestore && (
        <Button variant="secondary" onClick={onRestore}>
          Undo This Preset
        </Button>
      )}
    </fieldset>
  );
}

interface PresetOptionProps {
  name: string;
  note: string;
  isChosen: boolean;
  isDisabled?: boolean;
  onChoose: () => void;
}

function PresetOption({ name, note, isChosen, isDisabled, onChoose }: PresetOptionProps) {
  return (
    <label className={styles.preset}>
      <input
        type="radio"
        name="preset"
        checked={isChosen}
        disabled={isDisabled}
        onChange={onChoose}
      />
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
