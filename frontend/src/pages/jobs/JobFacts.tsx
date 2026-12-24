import type { JobDetail } from '../../api/types';
import { RelativeDate } from '../../components/RelativeDate';
import { Fact } from './Fact';
import styles from './jobs.module.css';

export function JobFacts({ job }: { job: JobDetail }) {
  return (
    <dl className={styles.facts}>
      {job.department && <Fact label="Department">{job.department}</Fact>}
      {job.is_remote !== null && <Fact label="Remote">{job.is_remote ? 'Yes' : 'No'}</Fact>}
      {job.salary && <Fact label="Salary">{job.salary}</Fact>}
      {job.posted_at && (
        <Fact label="Posted">
          <RelativeDate value={job.posted_at} />
        </Fact>
      )}
      <Fact label="First seen">
        <RelativeDate value={job.first_seen_at} />
      </Fact>
    </dl>
  );
}
