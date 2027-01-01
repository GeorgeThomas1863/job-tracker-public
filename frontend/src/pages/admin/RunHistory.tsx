import { ColumnHeadings } from '../../components/ColumnHeadings';
import { Link } from 'react-router';
import type { Preset, Run } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { RelativeDate } from '../../components/RelativeDate';

const RUN_COLUMNS = {
  run: 'Run',
  status: 'Status',
  started: 'Started',
  companies: 'Companies',
  failed: 'Failed',
  found: 'Found',
  added: 'New',
  closed: 'Closed',
};

export function RunHistory({ runs, presets }: { runs: Run[]; presets: readonly Preset[] }) {
  return (
    <table className="responsive">
      <ColumnHeadings columns={RUN_COLUMNS} />
      <tbody>
        {runs.map((run) => (
          <tr key={run.id}>
            <td data-label={RUN_COLUMNS.run}>
              <Link to={`/admin/runs/${run.id}`}>Run {run.id}</Link> ({run.trigger}
              {describePreset(run, presets)})
            </td>
            <td data-label={RUN_COLUMNS.status}>
              <StatusBadge status={run.status} />
            </td>
            <td data-label={RUN_COLUMNS.started}>
              {run.started_at ? <RelativeDate value={run.started_at} /> : 'Not started'}
            </td>
            <td data-label={RUN_COLUMNS.companies}>
              {run.boards_done} of {run.boards_total}
            </td>
            <td data-label={RUN_COLUMNS.failed}>{run.boards_failed}</td>
            <td data-label={RUN_COLUMNS.found}>{run.jobs_found}</td>
            <td data-label={RUN_COLUMNS.added}>{run.jobs_new}</td>
            <td data-label={RUN_COLUMNS.closed}>{run.jobs_closed}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function describePreset(run: Run, presets: readonly Preset[]): string {
  const preset = presets.find((candidate) => candidate.id === run.preset_id);
  return preset ? `, ${preset.name} only` : '';
}
