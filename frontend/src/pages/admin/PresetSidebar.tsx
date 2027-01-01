import type { Preset } from '../../api/types';
import styles from './PresetSidebar.module.css';

interface PresetSidebarProps {
  presets: readonly Preset[];
  chosenId: number | undefined;
  companyTotal: number | undefined;
  onChoose: (presetId: number | undefined) => void;
}

export function PresetSidebar({ presets, chosenId, companyTotal, onChoose }: PresetSidebarProps) {
  return (
    <nav aria-label="Presets" className={styles.sidebar}>
      <button type="button" aria-pressed={!chosenId} onClick={() => onChoose(undefined)}>
        All companies <small>{companyTotal}</small>
      </button>
      {presets.map((preset) => (
        <button
          key={preset.id}
          type="button"
          aria-pressed={preset.id === chosenId}
          onClick={() => onChoose(preset.id)}
        >
          {preset.name} <small>{preset.company_count || 'no list'}</small>
        </button>
      ))}
    </nav>
  );
}
