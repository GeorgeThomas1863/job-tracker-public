import type { JobDetail } from '../../api/types';
import { FlagList } from './FlagList';

export function JobVerdict({ job }: { job: JobDetail }) {
  const summary = job.summary || job.quick_reason;
  return (
    <section>
      {summary && <p>{summary}</p>}
      <FlagList title="Good signs" flags={job.green_flags} />
      <FlagList title="Warnings" flags={job.red_flags} />
    </section>
  );
}
