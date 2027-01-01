import type { JobSummary } from '../../api/types';
import { InfoGrid } from './InfoGrid';
import { describeVerdicts, joinCounts, readMatchState } from './matchState';
import { ProgressRow } from './ProgressRow';
import { RunCard } from './RunCard';

export function MatchCards({ summary }: { summary: JobSummary }) {
  const { state, run } = readMatchState(summary);
  return (
    <>
      <RunCard title="Batch Filter" state={state}>
        {state === 'running' && !run && <p>Waiting to start…</p>}
        {run && (
          <>
            <ProgressRow label="Jobs checked" done={run.checked} total={run.total} />
            <InfoGrid rows={{ 'Verdicts so far': describeVerdicts(run) }} />
          </>
        )}
      </RunCard>
      {/* Each job is graded right after it passes the filter, so there is no total to count toward. */}
      <RunCard title="Grade Leads" state={run ? state : 'idle'}>
        {run && <InfoGrid rows={{ 'Graded so far': joinCounts([[run.graded, 'graded']]) }} />}
      </RunCard>
    </>
  );
}
