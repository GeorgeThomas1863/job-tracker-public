import type { JobSummary, MatchProgress } from '../../api/types';
import type { CardState } from './RunCard';

interface MatchState {
  state: CardState;
  // Null while nothing has run, or while the next run waits for the worker.
  run: MatchProgress | null;
}

export function readMatchState({ is_matching, run }: JobSummary): MatchState {
  if (is_matching) return { state: 'running', run: run?.finished_at ? null : run };
  if (!run) return { state: 'idle', run };
  // The worker gave up before it reached the end.
  return { state: run.finished_at ? 'done' : 'stopped', run };
}

export function describeVerdicts(run: MatchProgress): string {
  // Jobs that left the search while they waited keep their old result.
  const skipped = Math.max(0, run.checked - run.graded - run.rejected - run.failed);
  return joinCounts([
    [run.graded, 'pass'],
    [run.rejected, 'fail'],
    [run.failed, 'error'],
    [skipped, 'skipped'],
  ]);
}

export function joinCounts(counts: readonly (readonly [number, string])[]): string {
  const parts: string[] = [];
  for (const [count, label] of counts) {
    if (count > 0) parts.push(`${count.toLocaleString()} ${label}`);
  }
  return parts.join(' · ') || 'None yet';
}
