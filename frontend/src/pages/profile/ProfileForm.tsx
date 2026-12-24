import type { Profile, User } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import AboutSection from './AboutSection';
import LocationSection from './LocationSection';
import PaySection from './PaySection';
import PreferencesSection from './PreferencesSection';
import RescoreAction from './RescoreAction';
import ResumeFill from './ResumeFill';
import SavedNotice from './SavedNotice';
import TargetSection from './TargetSection';
import { useSaveProfile } from './useProfile';
import { useProfileForm } from './useProfileForm';
import { useUnsavedChangesWarning } from './useUnsavedChangesWarning';
import styles from './ProfilePage.module.css';

interface ProfileFormProps {
  user: User;
  profile: Profile;
}

export default function ProfileForm({ user, profile }: ProfileFormProps) {
  const { values, filled, isDirty, setField, applyDraft, markSaved } = useProfileForm(profile);
  const save = useSaveProfile(user.id, markSaved);
  useUnsavedChangesWarning(isDirty);
  const isConfirmed = Boolean(profile.confirmed_at);
  return (
    <div className={styles.page}>
      <p>Only one target title or title keyword is required. Everything else is optional.</p>
      <ResumeFill
        userId={user.id}
        isVerified={user.is_verified}
        hasResume={profile.has_resume}
        filled={filled}
        onDraft={applyDraft}
      />
      <form
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(values);
        }}
      >
        <fieldset className={styles.sections} disabled={save.isPending}>
          <TargetSection values={values} setField={setField} />
          <LocationSection values={values} setField={setField} />
          <PaySection values={values} setField={setField} />
          <AboutSection values={values} setField={setField} />
          <PreferencesSection values={values} setField={setField} />
        </fieldset>
        <div className={styles.saveBar}>
          <FormError error={save.error} />
          {save.isSuccess && !isDirty && <SavedNotice isVerified={user.is_verified} />}
          <Button type="submit" busy={save.isPending}>
            {isConfirmed ? 'Save changes' : 'Confirm profile'}
          </Button>
        </div>
      </form>
      {isConfirmed && <RescoreAction />}
    </div>
  );
}
