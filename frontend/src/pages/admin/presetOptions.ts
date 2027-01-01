import type { Preset } from '../../api/types';

export function makePresetOptions(presets: readonly Preset[]) {
  const options = [{ value: '', label: 'All' }];
  for (const preset of presets) options.push({ value: String(preset.id), label: preset.name });
  return options;
}
