import type { Preset } from '../../api/types';
import type { PresetView } from './presetView';

// Asks only when the change switches a preset between its own list and every company.
export function confirmCompanyPresets(
  presets: readonly Preset[],
  before: readonly number[],
  after: readonly number[],
): boolean {
  const warnings = [];
  for (const preset of presets) {
    const wasListed = before.includes(preset.id);
    if (wasListed === after.includes(preset.id)) continue;
    const warning = describeScopeChange({ preset, isListed: wasListed }, 1);
    if (warning) warnings.push(warning);
  }
  return warnings.length === 0 || window.confirm(`${warnings.join('\n')}\n\nContinue?`);
}

export function confirmBulkChange(view: PresetView, count: number): boolean {
  const { preset, isListed } = view;
  const companies = count === 1 ? '1 company' : `${count} companies`;
  const question = isListed
    ? `Remove ${companies} from ${preset.name}?`
    : `Add ${companies} to ${preset.name}?`;
  return window.confirm([question, describeScopeChange(view, count)].join('\n\n').trim());
}

function describeScopeChange({ preset, isListed }: PresetView, count: number): string {
  if (isListed && count === preset.company_count)
    return `This empties the ${preset.name} list, so ${preset.name} will search all companies.`;
  if (!isListed && preset.company_count === 0)
    return `${preset.name} searches all companies now. After this it will search only ${count}.`;
  return '';
}
