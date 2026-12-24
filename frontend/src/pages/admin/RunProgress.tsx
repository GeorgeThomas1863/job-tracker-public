import type { Run } from '../../api/types';
import { FormError } from '../../components/FormError';
import { StatusBadge } from '../../components/StatusBadge';
import { StopRunButton } from './StopRunButton';
import { isRunActive } from './useRuns';

export function RunProgress({ run }: { run: Run }) {
  return (
    <>
      <StatusBadge status={run.status} />
      <p>
        {run.boards_done} of {run.boards_total} companies done, {run.boards_failed} failed.
      </p>
      <progress
        aria-label="Companies done"
        value={run.boards_done}
        max={Math.max(1, run.boards_total)}
      />
      <p>
        {run.jobs_found} jobs found, {run.jobs_new} new, {run.jobs_closed} closed.
      </p>
      <FormError error={run.error} />
      {isRunActive(run) && <StopRunButton run={run} />}
    </>
  );
}
