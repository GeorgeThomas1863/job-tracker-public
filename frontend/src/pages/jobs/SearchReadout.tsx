import { describeCompanies } from '../profile/PresetPicker';
import { usePresets, useProfile } from '../profile/useProfile';
import styles from './controls.module.css';

export function SearchReadout({ userId }: { userId: string }) {
  const { data: profile } = useProfile(userId);
  const { data: presets } = usePresets();
  if (!profile || !presets) return null;
  const preset = presets.find((candidate) => candidate.id === profile.preset_id);
  return (
    <dl className={styles.readout}>
      <div>
        <dt>Started from</dt>
        <dd>{preset?.name ?? 'None'}</dd>
      </div>
      <div>
        <dt>Search terms</dt>
        <dd>{profile.target_titles.length + profile.title_keywords.length}</dd>
      </div>
      <div>
        <dt>Searching</dt>
        <dd>{describeCompanies(preset?.company_count ?? 0)}</dd>
      </div>
    </dl>
  );
}
