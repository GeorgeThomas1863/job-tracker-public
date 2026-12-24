import { FormError } from '../../components/FormError';
import { SidePanel } from '../../components/SidePanel';
import { Spinner } from '../../components/Spinner';
import { AppliedDateField } from './AppliedDateField';
import { HideButton } from './HideButton';
import { JobFacts } from './JobFacts';
import { JobHeading } from './JobHeading';
import { JobScore } from './JobScore';
import { JobVerdict } from './JobVerdict';
import { NotesField } from './NotesField';
import { StatusSelect } from './StatusSelect';
import { useJobDetail } from './useJobs';
import { useJobDraft } from './useJobDraft';
import { useSaveBeforeLeaving } from './useSaveBeforeLeaving';
import styles from './jobs.module.css';

export function JobPanel({ id, onClose }: { id: number; onClose: () => void }) {
  const { data: job, error } = useJobDetail(id);
  const notes = useJobDraft(id, job?.notes ?? '', (text) => ({ notes: text }));
  const appliedDate = useJobDraft(id, job?.applied_on ?? '', (text) => ({
    applied_on: text || null,
  }));
  useSaveBeforeLeaving([notes, appliedDate]);

  return (
    <SidePanel open title={job?.title ?? 'Job'} onClose={onClose}>
      <FormError error={error} />
      {!job && !error && <Spinner />}
      {job && (
        <div className={styles.details}>
          <JobHeading job={job} />
          <JobScore job={job} />
          <JobVerdict job={job} />
          <JobFacts job={job} />
          <div className={styles.tracking}>
            <div>
              <StatusSelect job={job} label="Status" />
            </div>
            <div>
              <AppliedDateField appliedDate={appliedDate} />
            </div>
          </div>
          <NotesField notes={notes} />
          <HideButton job={job} />
          {job.description && (
            <section>
              <h3>Description</h3>
              <p className={styles.description}>{job.description}</p>
            </section>
          )}
        </div>
      )}
    </SidePanel>
  );
}
