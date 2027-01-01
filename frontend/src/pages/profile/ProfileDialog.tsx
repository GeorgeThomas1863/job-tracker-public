import { useNavigate } from 'react-router';
import type { User } from '../../api/types';
import { Dialog } from '../../components/Dialog';
import { FormError } from '../../components/FormError';
import { Spinner } from '../../components/Spinner';
import { RUN_STATS_URL } from '../runStats/useRunStats';
import ProfileEditor from './ProfileEditor';
import { SAVED_STATE } from './useUnsavedChangesWarning';
import { usePresets, useProfile } from './useProfile';
import { useProfileDialog } from './useProfileDialog';
import styles from './ProfileDialog.module.css';

export function ProfileDialog({ user }: { user: User }) {
  const navigate = useNavigate();
  const dialog = useProfileDialog();
  const profile = useProfile(user.id);
  const presets = usePresets();
  // Another user may have edited the preset, so an older cached copy is never put in the form.
  const isLoaded = profile.isFetchedAfterMount && presets.isFetchedAfterMount;
  const error = profile.error ?? presets.error;

  function closeAfterSave(startsScoring: boolean) {
    if (startsScoring) void navigate(RUN_STATS_URL, { replace: true, state: SAVED_STATE });
    else dialog.turnOff(SAVED_STATE);
  }

  return (
    <Dialog
      open
      title={user.has_confirmed_profile ? 'Edit job profile' : 'Set up your job profile'}
      className={styles.dialog}
      onClose={() => dialog.turnOff()}
    >
      {profile.data && presets.data && isLoaded ? (
        <ProfileEditor
          user={user}
          profile={profile.data}
          presets={presets.data}
          onSaved={closeAfterSave}
          onCancel={() => dialog.turnOff()}
        />
      ) : (
        <>
          <FormError error={error} />
          {!error && <Spinner label="Loading your profile…" />}
        </>
      )}
    </Dialog>
  );
}
