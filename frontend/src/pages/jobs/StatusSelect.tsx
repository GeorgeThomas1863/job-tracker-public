import { JOB_STATUSES, type JobListItem, type JobUpdate } from '../../api/types';
import { FormError } from '../../components/FormError';
import { SelectField } from '../../components/SelectField';
import { makeStatusOptions } from './jobDisplay';
import { formatLocalDate } from './localDate';
import { useUpdateJob } from './useJobs';

interface StatusSelectProps {
  job: JobListItem;
  label: string;
  className?: string;
}

export function StatusSelect({ job, label, className }: StatusSelectProps) {
  const update = useUpdateJob(job.id);
  const status = update.isPending ? update.variables.status : job.status;
  return (
    <>
      <SelectField
        label={label}
        className={className}
        options={makeStatusOptions(JOB_STATUSES, 'None')}
        value={status ?? ''}
        onChange={(event) => update.mutate(makeStatusChange(event.target.value))}
      />
      <FormError error={update.error} />
    </>
  );
}

function makeStatusChange(value: string): JobUpdate {
  const status = JOB_STATUSES.find((candidate) => candidate === value) ?? null;
  if (status !== 'applied') return { status };
  return { status, local_date: formatLocalDate(new Date()) };
}
