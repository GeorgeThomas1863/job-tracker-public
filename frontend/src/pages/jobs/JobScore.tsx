import type { JobDetail } from '../../api/types';
import { ScoreBadge } from '../../components/ScoreBadge';
import { ScoreBars } from './ScoreBars';
import styles from './jobs.module.css';

export function JobScore({ job }: { job: JobDetail }) {
  return (
    <section>
      <h3 className={styles.scoreHeading}>
        Score <ScoreBadge score={job.score} />
      </h3>
      {job.category_points && <ScoreBars points={job.category_points} />}
    </section>
  );
}
