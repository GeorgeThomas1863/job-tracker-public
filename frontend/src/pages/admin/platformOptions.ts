import { PLATFORM_LABELS } from '../../api/labels';
import { PLATFORMS } from '../../api/types';

export function makePlatformOptions() {
  const options = [];
  for (const platform of PLATFORMS)
    options.push({ value: platform, label: PLATFORM_LABELS[platform] });
  return options;
}
