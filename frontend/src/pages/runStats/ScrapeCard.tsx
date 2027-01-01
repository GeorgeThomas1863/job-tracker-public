import { Link } from 'react-router';
import type { Run, RunStatus } from '../../api/types';
import { FormError } from '../../components/FormError';
import { StopRunButton } from '../admin/StopRunButton';
import { isRunActive, useRuns } from '../admin/useRuns';
import { InfoGrid } from './InfoGrid';
import { joinCounts } from './matchState';
import { ProgressRow } from './ProgressRow';
import { RunCard, type CardState } from './RunCard';

const CARD_STATES: Record<RunStatus, CardState> = {
  queued: 'running',
  running: 'running',
  stopping: 'running',
  stopped: 'stopped',
  finished: 'done',
  failed: 'error',
};

export function ScrapeCard() {
  const { data, error } = useRuns(1, { isWatched: true });
  const run = data?.items[0];
  return (
    <>
      <FormError error={error} />
      <RunCard title="ATS Search" state={run ? CARD_STATES[run.status] : 'idle'}>
        {run && <ScrapeProgress run={run} />}
      </RunCard>
    </>
  );
}

function ScrapeProgress({ run }: { run: Run }) {
  return (
    <>
      <ProgressRow label="Boards done" done={run.boards_done} total={run.boards_total} />
      <InfoGrid
        rows={{
          Outcomes: joinCounts([
            [run.boards_done - run.boards_failed, 'ok'],
            [run.boards_failed, 'failed'],
          ]),
          Jobs: joinCounts([
            [run.jobs_found, 'found'],
            [run.jobs_new, 'new'],
            [run.jobs_closed, 'closed'],
          ]),
        }}
      />
      <FormError error={run.error} />
      <Link to={`/admin/runs/${run.id}`}>Every board in this run</Link>
      {isRunActive(run) && <StopRunButton run={run} />}
    </>
  );
}
