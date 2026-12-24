import type { JobDetail } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useUpdateJob } from './useJobs';

export function HideButton({ job }: { job: JobDetail }) {
  const update = useUpdateJob(job.id);
  return (
    <div>
      <Button
        variant="secondary"
        busy={update.isPending}
        onClick={() => update.mutate({ is_hidden: !job.is_hidden })}
      >
        {job.is_hidden ? 'Restore job' : 'Hide job'}
      </Button>
      <FormError error={update.error} />
    </div>
  );
}
