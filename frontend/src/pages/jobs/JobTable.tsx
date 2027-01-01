import { Fragment, useState } from 'react';
import {
  DEFAULT_JOB_SORT,
  DEFAULT_SORT_DIRECTION,
  type JobListItem,
  type JobQuery,
  type JobSort,
  type SortDirection,
} from '../../api/types';
import { SortableHeader } from '../../components/SortableHeader';
import { JOB_COLUMNS, SCORE_CATEGORIES } from './jobDisplay';
import { JobRow } from './JobRow';
import styles from './jobs.module.css';

interface JobTableProps {
  jobs: JobListItem[];
  query: JobQuery;
  onSort: (sort: JobSort, direction: SortDirection) => void;
  onOpen: (id: number) => void;
}

export function JobTable({ jobs, query, onSort, onOpen }: JobTableProps) {
  const [hasPoints, setHasPoints] = useState(false);
  const fields = Object.keys(JOB_COLUMNS) as JobSort[];
  return (
    <div className={hasPoints ? styles.wideTable : undefined}>
      <table className={styles.table}>
        <colgroup>
          {fields.map((field) => (
            <Fragment key={field}>
              <col className={styles[field]} />
              {field === 'score' && hasPoints && (
                <col span={SCORE_CATEGORIES.length} className={styles.points} />
              )}
            </Fragment>
          ))}
          <col className={styles.notes} />
          <col className={styles.options} />
        </colgroup>
        <thead>
          <tr>
            {fields.map((field) => (
              <Fragment key={field}>
                <SortableHeader
                  field={field}
                  label={JOB_COLUMNS[field]}
                  sort={query.sort ?? DEFAULT_JOB_SORT}
                  direction={query.direction ?? DEFAULT_SORT_DIRECTION}
                  onSort={onSort}
                >
                  {field === 'score' && (
                    <PointsToggle isOpen={hasPoints} onToggle={() => setHasPoints(!hasPoints)} />
                  )}
                </SortableHeader>
                {field === 'score' && hasPoints && <PointsHeadings />}
              </Fragment>
            ))}
            <th scope="col" className={styles.plainHeading}>
              Notes
            </th>
            <th scope="col" className={styles.plainHeading}>
              <span className="visually-hidden">Details</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {jobs.map((job) => (
            <JobRow key={job.id} job={job} hasPoints={hasPoints} onOpen={onOpen} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PointsToggle({ isOpen, onToggle }: { isOpen: boolean; onToggle: () => void }) {
  return (
    <button
      type="button"
      className={styles.pointsToggle}
      aria-label="Score breakdown"
      aria-expanded={isOpen}
      onClick={onToggle}
    >
      {isOpen ? '−' : '+'}
    </button>
  );
}

function PointsHeadings() {
  return SCORE_CATEGORIES.map(({ field, label, heading, maximum }) => (
    <th key={field} scope="col" title={`${label}, out of ${maximum}`}>
      {heading}
    </th>
  ));
}
