import type { JobListItem } from '../../api/types';
import { ScoreBadge } from '../../components/ScoreBadge';
import { RelativeDate } from '../../components/RelativeDate';
import { StatusSelect } from './StatusSelect';
import styles from './jobs.module.css';

export function JobRow({ job, onOpen }: { job: JobListItem; onOpen: (id: number) => void }) {
  return (
    <tr className={styles.row} onClick={() => onOpen(job.id)}>
      <td className={styles.score}>
        <ScoreBadge score={job.score} />
      </td>
      <td className={styles.title}>
        <div className={styles.titleLine}>
          {/* Keyboard and pointer presses both reach the row's click handler. */}
          <button type="button" className={styles.titleButton} title={job.title}>
            {job.title}
          </button>
          {job.is_closed && <span className={styles.closed}>Closed</span>}
        </div>
      </td>
      <td className={styles.company} title={job.company_name}>
        {job.company_name}
      </td>
      <td className={styles.location} title={job.location ?? undefined}>
        {job.location}
        {job.distance_miles !== null && `${job.location ? ' · ' : ''}${job.distance_miles} mi`}
      </td>
      <td className={styles.salary} title={job.salary ?? undefined}>
        {job.salary}
      </td>
      <td className={styles.posted}>{job.posted_at && <RelativeDate value={job.posted_at} />}</td>
      <td className={styles.status} onClick={(event) => event.stopPropagation()}>
        <StatusSelect job={job} label={`Status for ${job.title}`} className={styles.rowStatus} />
      </td>
    </tr>
  );
}
