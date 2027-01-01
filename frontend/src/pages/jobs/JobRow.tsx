import type { JobListItem } from '../../api/types';
import { readScoreStrength } from '../../components/scoreStrength';
import { ShortDate } from '../../components/ShortDate';
import { formatSalary } from './formatSalary';
import { SCORE_CATEGORIES } from './jobDisplay';
import { NotesCell } from './NotesCell';
import { StatusSelect } from './StatusSelect';
import styles from './jobs.module.css';

interface JobRowProps {
  job: JobListItem;
  hasPoints: boolean;
  onOpen: (id: number) => void;
}

export function JobRow({ job, hasPoints, onOpen }: JobRowProps) {
  return (
    <tr
      className={styles.row}
      data-status={job.status ?? 'none'}
      data-strength={readScoreStrength(job.score)}
    >
      <td className={styles.status}>
        <StatusSelect job={job} label={`Status for ${job.title}`} className={styles.rowStatus} />
      </td>
      <td className={styles.posted}>{job.posted_at && <ShortDate value={job.posted_at} />}</td>
      <td className={styles.score}>{job.score ?? '—'}</td>
      {hasPoints && <PointsCells job={job} />}
      <td className={styles.company} title={job.company_name}>
        <PostingLink url={job.url} text={job.company_name} />
      </td>
      <td className={styles.title} title={job.title}>
        <div className={styles.titleLine}>
          <PostingLink url={job.url} text={job.title} />
          {job.is_closed && <span className={styles.closed}>Closed</span>}
        </div>
      </td>
      <td className={styles.salary} title={job.salary ?? undefined}>
        {job.salary && formatSalary(job.salary)}
      </td>
      <td className={styles.location} title={job.location ?? undefined}>
        {job.location}
        {job.distance_miles !== null && `${job.location ? ' · ' : ''}${job.distance_miles} mi`}
      </td>
      <td className={styles.notes}>
        <NotesCell job={job} />
      </td>
      <td className={styles.options}>
        <button
          type="button"
          aria-label={`Details for ${job.title}`}
          onClick={() => onOpen(job.id)}
        >
          ⋮
        </button>
      </td>
    </tr>
  );
}

function PostingLink({ url, text }: { url: string; text: string }) {
  return (
    <a href={url} target="_blank" rel="noopener noreferrer">
      {text}
    </a>
  );
}

function PointsCells({ job }: { job: JobListItem }) {
  return SCORE_CATEGORIES.map(({ field }) => (
    <td key={field} className={styles.points}>
      {job.category_points?.[field] ?? '—'}
    </td>
  ));
}
