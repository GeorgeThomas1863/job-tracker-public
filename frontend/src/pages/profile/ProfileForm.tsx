import type { Preset, Profile, User } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import AboutSection from './AboutSection';
import LocationSection from './LocationSection';
import PaySection from './PaySection';
import PreferencesSection from './PreferencesSection';
import RescoreAction from './RescoreAction';
import ResumeFill from './ResumeFill';
import SavedNotice from './SavedNotice';
import TargetSection from './TargetSection';
import { useIsProfileChanging, useSaveProfile } from './useProfile';
import { useProfileForm } from './useProfileForm';
import { useUnsavedChangesWarning } from './useUnsavedChangesWarning';
import styles from './ProfilePage.module.css';

interface ProfileFormProps {
  user: User;
  profile: Profile;
  preset?: Preset;
}

export default function ProfileForm({ user, profile, preset }: ProfileFormProps) {
  const { values, version, filled, isDirty, setField, applyDraft, markSaved } =
    useProfileForm(profile);
  const edit =
    profile.preset_id === null ? null : { presetId: profile.preset_id, profileVersion: version };
  const save = useSaveProfile(user.id, edit, markSaved);
  const isChanging = useIsProfileChanging();
  useUnsavedChangesWarning(isDirty);
  const isConfirmed = Boolean(profile.confirmed_at);
  return (
    <div className={styles.page}>
      {preset && (
        <Notice tone="warning">
          This is the shared {preset.name} preset. Saving here changes it for everyone who uses it.
        </Notice>
      )}
      <p>Only one target title or title keyword is required. Everything else is optional.</p>
      {!preset && (
        <ResumeFill
          userId={user.id}
          isVerified={user.is_verified}
          hasResume={profile.has_resume}
          filled={filled}
          onDraft={applyDraft}
        />
      )}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(values);
        }}
      >
        <fieldset className={styles.sections} disabled={isChanging}>
          <TargetSection values={values} setField={setField} />
          <LocationSection values={values} setField={setField} />
          <PaySection values={values} setField={setField} />
          <AboutSection values={values} setField={setField} />
          <PreferencesSection values={values} setField={setField} />
        </fieldset>
        <div className={styles.saveBar}>
          <FormError error={save.error} />
          {save.isSuccess && !isDirty && <SavedNotice isVerified={user.is_verified} />}
          <Button type="submit" busy={save.isPending} disabled={isChanging}>
            {isConfirmed ? 'Save changes' : 'Confirm profile'}
          </Button>
        </div>
      </form>
      {isConfirmed && <RescoreAction />}
    </div>
  );
}
