import { Button } from '../../components/Button';
import { EmptyState } from '../../components/EmptyState';
import { FormError } from '../../components/FormError';
import { useCurrentUser } from '../../session/useCurrentUser';
import { useProfileDialog } from '../profile/useProfileDialog';
import { useJobSummary } from './useJobs';

export function NoJobs() {
  const { turnOn: openProfile } = useProfileDialog();
  const { data: user } = useCurrentUser();
  const { data: summary, error } = useJobSummary();
  if (user?.has_confirmed_profile === false)
    return (
      <EmptyState
        title="Finish your profile to see jobs"
        action={<Button onClick={openProfile}>Finish Setup</Button>}
      />
    );
  if (error) return <FormError error={error} />;
  if (summary?.is_matching && summary.total_scored === 0)
    return (
      <EmptyState title="Scoring your first jobs" description="They appear here one by one." />
    );
  if (summary?.total_scored === 0)
    return (
      <EmptyState
        title="Nothing found yet"
        action={<Button onClick={openProfile}>Edit My Profile</Button>}
      />
    );
  return <EmptyState title="No jobs match these filters" />;
}
