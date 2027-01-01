import { useState } from 'react';
import type { Preset, Profile, User } from '../../api/types';
import { DistanceForm } from '../../components/DistanceForm';
import { FormError } from '../../components/FormError';
import { Spinner } from '../../components/Spinner';
import { useCurrentUser } from '../../session/useCurrentUser';
import PresetChoice from './PresetChoice';
import PresetSwitch from './PresetSwitch';
import ProfileForm from './ProfileForm';
import { usePresets, useProfile } from './useProfile';
import styles from './ProfilePage.module.css';

export default function ProfilePage() {
  const { data: user } = useCurrentUser();
  const profile = useProfile(user?.id);
  const presets = usePresets();
  // Another user may have edited the preset, so an older cached copy is never put in the form.
  const isLoaded = profile.isFetchedAfterMount && presets.isFetchedAfterMount;
  const error = profile.error ?? presets.error;
  return (
    <div className={styles.column}>
      <h1>Profile</h1>
      {user && profile.data && presets.data && isLoaded ? (
        <>
          <DistanceForm key={profile.data.preset_id ?? 'own'} />
          <ProfileSetup key={user.id} user={user} profile={profile.data} presets={presets.data} />
        </>
      ) : (
        <>
          <FormError error={error} />
          {!error && <Spinner label="Loading your profile…" />}
        </>
      )}
    </div>
  );
}

interface ProfileSetupProps {
  user: User;
  profile: Profile;
  presets: readonly Preset[];
}

function ProfileSetup({ user, profile, presets }: ProfileSetupProps) {
  const [isCreatingOwn, setIsCreatingOwn] = useState(false);
  if (!profile.confirmed_at && !isCreatingOwn) {
    return <PresetChoice userId={user.id} presets={presets} onOwn={() => setIsCreatingOwn(true)} />;
  }
  const preset = presets.find((candidate) => candidate.id === profile.preset_id);
  // A new key after a switch fills the form with the new profile.
  const key = profile.preset_id ?? 'own';
  return (
    <>
      {profile.confirmed_at && (
        <PresetSwitch key={`switch-${key}`} userId={user.id} profile={profile} presets={presets} />
      )}
      <ProfileForm key={`form-${key}`} user={user} profile={profile} preset={preset} />
    </>
  );
}
