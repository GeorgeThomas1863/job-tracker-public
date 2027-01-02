import type { Preset } from '../../api/types';
import { Checkbox } from '../../components/Checkbox';
import { describeCompanies } from './PresetPicker';

interface PresetCompaniesProps {
  preset: Preset | undefined;
  isUsed: boolean;
  onChange: (isUsed: boolean) => void;
}

export default function PresetCompanies({ preset, isUsed, onChange }: PresetCompaniesProps) {
  if (!preset || preset.company_count === 0) return null;
  return (
    <Checkbox
      label={`Search only the ${preset.name} preset’s ${describeCompanies(preset.company_count)}`}
      checked={isUsed}
      onChange={(event) => onChange(event.target.checked)}
    />
  );
}
