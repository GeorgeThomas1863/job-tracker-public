import { ColumnHeadings } from '../../components/ColumnHeadings';
import { BOARD_STATUSES, type BoardResult } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { formatDuration } from './formatDuration';

const BOARD_COLUMNS = {
  company: 'Company',
  result: 'Result',
  found: 'Found',
  added: 'New',
  closed: 'Closed',
  time: 'Time',
  error: 'Error',
};

export function RunBoards({ boards }: { boards: BoardResult[] }) {
  return (
    <table className="responsive">
      <ColumnHeadings columns={BOARD_COLUMNS} />
      <tbody>
        {[...boards].sort(compareFailuresFirst).map((board) => (
          <tr key={board.company_id}>
            <td data-label={BOARD_COLUMNS.company}>{board.company_name}</td>
            <td data-label={BOARD_COLUMNS.result}>
              <StatusBadge status={board.status} />
            </td>
            <td data-label={BOARD_COLUMNS.found}>{board.jobs_found}</td>
            <td data-label={BOARD_COLUMNS.added}>{board.jobs_new}</td>
            <td data-label={BOARD_COLUMNS.closed}>{board.jobs_closed}</td>
            <td data-label={BOARD_COLUMNS.time}>{formatDuration(board.duration_ms)}</td>
            <td data-label={BOARD_COLUMNS.error}>{board.error}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// BOARD_STATUSES runs from best to worst.
function compareFailuresFirst(left: BoardResult, right: BoardResult): number {
  const severity = BOARD_STATUSES.indexOf(right.status) - BOARD_STATUSES.indexOf(left.status);
  return severity || left.company_name.localeCompare(right.company_name);
}
