import type { Preset } from '../../api/types';
import { Checkbox } from '../../components/Checkbox';
import { togglePreset } from './togglePreset';

interface PresetChecksProps {
  presets: readonly Preset[];
  chosen: readonly number[];
  onChange: (chosen: number[]) => void;
}

export function PresetChecks({ presets, chosen, onChange }: PresetChecksProps) {
  if (presets.length === 0) return null;
  return (
    <fieldset>
      <legend>Presets</legend>
      <p>
        A preset searches only the companies checked for it. With none checked, it searches all.
      </p>
      {presets.map((preset) => (
        <Checkbox
          key={preset.id}
          label={preset.name}
          checked={chosen.includes(preset.id)}
          onChange={() => onChange(togglePreset(chosen, preset.id))}
        />
      ))}
    </fieldset>
  );
}
