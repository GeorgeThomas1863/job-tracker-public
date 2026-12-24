import {
  DEFAULT_JOB_SORT,
  DEFAULT_SORT_DIRECTION,
  type JobListItem,
  type JobQuery,
  type JobSort,
  type SortDirection,
} from '../../api/types';
import { SortableHeader } from '../../components/SortableHeader';
import { JOB_COLUMNS } from './jobDisplay';
import { JobRow } from './JobRow';
import styles from './jobs.module.css';

interface JobTableProps {
  jobs: JobListItem[];
  query: JobQuery;
  onSort: (sort: JobSort, direction: SortDirection) => void;
  onOpen: (id: number) => void;
}

export function JobTable({ jobs, query, onSort, onOpen }: JobTableProps) {
  const fields = Object.keys(JOB_COLUMNS) as JobSort[];
  return (
    <table className={styles.table}>
      <colgroup>
        {fields.map((field) => (
          <col key={field} className={styles[field]} />
        ))}
      </colgroup>
      <thead>
        <tr>
          {fields.map((field) => (
            <SortableHeader
              key={field}
              field={field}
              label={JOB_COLUMNS[field]}
              sort={query.sort ?? DEFAULT_JOB_SORT}
              direction={query.direction ?? DEFAULT_SORT_DIRECTION}
              onSort={onSort}
            />
          ))}
        </tr>
      </thead>
      <tbody>
        {jobs.map((job) => (
          <JobRow key={job.id} job={job} onOpen={onOpen} />
        ))}
      </tbody>
    </table>
  );
}
