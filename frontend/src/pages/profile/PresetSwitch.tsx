import { useState } from 'react';
import type { Preset, Profile } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { SelectField } from '../../components/SelectField';
import { readProfileValues } from './profileValues';
import { useChoosePreset, useIsProfileChanging, useSaveProfile } from './useProfile';
import styles from './ProfilePage.module.css';

const OWN = 'own';

interface PresetSwitchProps {
  userId: string;
  profile: Profile;
  presets: readonly Preset[];
}

export default function PresetSwitch({ userId, profile, presets }: PresetSwitchProps) {
  const current = profile.preset_id === null ? OWN : String(profile.preset_id);
  const [chosen, setChosen] = useState(current);
  const choose = useChoosePreset(userId);
  const saveOwn = useSaveProfile(userId, null);
  const isChanging = useIsProfileChanging();

  function switchProfile() {
    if (!window.confirm(describeLoss(current))) return;
    if (chosen === OWN) saveOwn.mutate(readProfileValues(profile));
    else choose.mutate(Number(chosen));
  }

  return (
    <div className={styles.switch}>
      <SelectField
        label="Profile in use"
        hint="Your own profile starts as a copy of the preset you leave."
        options={makeOptions(presets)}
        value={chosen}
        onChange={(event) => setChosen(event.target.value)}
      />
      <Button
        variant="secondary"
        busy={choose.isPending || saveOwn.isPending}
        disabled={isChanging || chosen === current}
        onClick={switchProfile}
      >
        Switch
      </Button>
      <FormError error={choose.error ?? saveOwn.error} />
    </div>
  );
}

function describeLoss(current: string): string {
  return current === OWN
    ? 'Replace your own profile with this preset? Your answers will be lost.'
    : 'Switch profile? Unsaved changes on this page will be lost.';
}

function makeOptions(presets: readonly Preset[]) {
  const options = [{ value: OWN, label: 'My own' }];
  for (const preset of presets) options.push({ value: String(preset.id), label: preset.name });
  return options;
}
