import type { Preset } from '../../api/types';
import { Notice } from '../../components/Notice';

interface PresetNoticeProps {
  preset: Preset | undefined;
  isSwitching: boolean;
}

export default function PresetNotice({ preset, isSwitching }: PresetNoticeProps) {
  if (!preset) return null;
  if (isSwitching)
    return <Notice>These are the {preset.name} preset’s answers. Save to use them.</Notice>;
  return (
    <Notice tone="warning">
      This is the shared {preset.name} preset. Saving here changes it for everyone who uses it.
    </Notice>
  );
}
