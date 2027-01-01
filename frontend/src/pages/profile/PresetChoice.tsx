import { useNavigate } from 'react-router';
import type { Preset } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useChoosePreset, useIsProfileChanging } from './useProfile';
import styles from './ProfilePage.module.css';

interface PresetChoiceProps {
  userId: string;
  presets: readonly Preset[];
  onOwn: () => void;
}

export default function PresetChoice({ userId, presets, onOwn }: PresetChoiceProps) {
  const navigate = useNavigate();
  const isChanging = useIsProfileChanging();
  const choose = useChoosePreset(userId, () => void navigate('/jobs'));
  return (
    <div className={styles.page}>
      <p>Pick a ready-made preset to go straight to your jobs, or describe the work you want.</p>
      <ul className={styles.presets} aria-label="Presets">
        {presets.map((preset) => (
          <li key={preset.id}>
            <Button
              busy={choose.isPending && choose.variables === preset.id}
              disabled={isChanging}
              onClick={() => choose.mutate(preset.id)}
            >
              Use the {preset.name} preset
            </Button>
          </li>
        ))}
        <li>
          <Button variant="secondary" disabled={isChanging} onClick={onOwn}>
            Create my own profile
          </Button>
        </li>
      </ul>
      <FormError error={choose.error} />
    </div>
  );
}
