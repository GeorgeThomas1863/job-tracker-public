import type { User } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useRescore } from '../profile/useProfile';
import { useProfileDialog } from '../profile/useProfileDialog';
import { useRunStats } from '../runStats/useRunStats';
import { RunAllButton } from './RunAllButton';
import { SearchReadout } from './SearchReadout';
import styles from './controls.module.css';

export function ControlBar({ user }: { user: User }) {
  const { turnOn: openProfile } = useProfileDialog();
  const runStats = useRunStats();
  const rescore = useRescore();
  return (
    <>
      <div className={styles.controls}>
        {user.is_admin && <RunAllButton />}
        <Button variant="green" onClick={openProfile}>
          Edit My Profile
        </Button>
        <Button onClick={openProfile}>Upload Resume</Button>
        <Button onClick={openProfile}>Change Preset</Button>
        <Button
          variant="blue"
          busy={rescore.isPending}
          disabled={!user.has_confirmed_profile}
          onClick={() => rescore.mutate(undefined, { onSuccess: runStats.turnOn })}
        >
          Re-score My Jobs
        </Button>
        {user.has_confirmed_profile && <SearchReadout userId={user.id} />}
      </div>
      <FormError error={rescore.error} />
    </>
  );
}
