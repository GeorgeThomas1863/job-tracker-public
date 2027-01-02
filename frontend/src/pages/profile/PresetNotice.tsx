import type { Preset } from '../../api/types';
import { Notice } from '../../components/Notice';

interface PresetNoticeProps {
  preset: Preset | undefined;
  isUntouched: boolean;
}

export default function PresetNotice({ preset, isUntouched }: PresetNoticeProps) {
  if (!preset) return null;
  if (isUntouched)
    return (
      <Notice>
        These are the {preset.name} preset’s answers. Change anything to make it yours.
      </Notice>
    );
  return (
    <Notice>
      Started from the {preset.name} preset. These are your own settings, and changes affect only
      you.
    </Notice>
  );
}
