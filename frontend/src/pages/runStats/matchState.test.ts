import { makeProgress, makeSummary } from '../../test/builders';
import { describeVerdicts, readMatchState } from './matchState';

const ENDED = makeProgress({ finished_at: '2026-01-01T00:05:00Z' });
const OPEN = makeProgress();

test.each([
  ['nothing has run', { is_matching: false, run: null }, 'idle', null],
  ['a run is under way', { is_matching: true, run: OPEN }, 'running', OPEN],
  [
    'the next run waits, so old numbers are not shown',
    { is_matching: true, run: ENDED },
    'running',
    null,
  ],
  ['a run finished', { is_matching: false, run: ENDED }, 'done', ENDED],
  ['the worker gave up', { is_matching: false, run: OPEN }, 'stopped', OPEN],
])('%s', (_case, changes, state, run) => {
  expect(readMatchState(makeSummary(changes))).toEqual({ state, run });
});

test('verdicts name only the results that happened', () => {
  expect(describeVerdicts(OPEN)).toBe('20 pass · 78 fail · 2 error');
  expect(describeVerdicts(makeProgress({ checked: 0, graded: 0, rejected: 0, failed: 0 }))).toBe(
    'None yet',
  );
  expect(describeVerdicts(makeProgress({ checked: 103 }))).toContain('3 skipped');
});
