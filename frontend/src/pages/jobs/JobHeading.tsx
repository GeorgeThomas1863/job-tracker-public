import type { JobDetail } from '../../api/types';
import styles from './jobs.module.css';

export function JobHeading({ job }: { job: JobDetail }) {
  return (
    <div>
      <p>
        {job.company_name}
        {job.location && ` · ${job.location}`}
        {job.is_closed && <span className={styles.closed}>Closed</span>}
      </p>
      <p>
        <a href={job.url} target="_blank" rel="noopener noreferrer">
          Original posting
        </a>
      </p>
    </div>
  );
}
