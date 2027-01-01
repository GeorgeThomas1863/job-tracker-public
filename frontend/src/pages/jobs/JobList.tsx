import { useEffect } from 'react';
import { DistanceForm } from '../../components/DistanceForm';
import { FormError } from '../../components/FormError';
import { Pagination } from '../../components/Pagination';
import { Spinner } from '../../components/Spinner';
import { useCurrentUser } from '../../session/useCurrentUser';
import { useProfileDialog } from '../profile/useProfileDialog';
import { RunStatsButton } from '../runStats/RunStatsButton';
import { RunStatsPanel } from '../runStats/RunStatsPanel';
import { useRunStats } from '../runStats/useRunStats';
import { CollapsibleFilters } from './CollapsibleFilters';
import { ControlBar } from './ControlBar';
import { JobFilters } from './JobFilters';
import { JobPanel } from './JobPanel';
import { JobTable } from './JobTable';
import { NoJobs } from './NoJobs';
import { useJobList, useJobSummary, useRefreshListOnScoring } from './useJobs';
import { countActiveFilters, useJobUrl, type JobView } from './useJobUrl';
import styles from './controls.module.css';

export function JobList({ view, title }: { view: JobView; title: string }) {
  const url = useJobUrl(view);
  const { query, openJobId, resetPage } = url;
  const { data: user } = useCurrentUser();
  const { data, error, isPending, isPlaceholderData } = useJobList(query);
  const { data: summary } = useJobSummary();
  const runStats = useRunStats();
  const profileDialog = useProfileDialog();
  const isDashboard = view === 'jobs';
  useRefreshListOnScoring(summary);
  // A new distance can leave the open page past the last one.
  const isPastEnd =
    data !== undefined && !isPlaceholderData && data.page > 1 && data.items.length === 0;
  useEffect(() => {
    if (isPastEnd) resetPage();
  }, [isPastEnd, resetPage]);
  return (
    <section>
      <h1 className="visually-hidden">{title}</h1>
      <div className={styles.bars}>
        {isDashboard && user && <ControlBar user={user} />}
        <CollapsibleFilters activeCount={countActiveFilters(view, query)}>
          <JobFilters
            view={view}
            query={query}
            onChange={url.setFilters}
            onClear={url.clearFilters}
          />
        </CollapsibleFilters>
        <div className={styles.lastRow}>
          {isDashboard && <DistanceForm />}
          <div className={styles.end}>
            {isDashboard && <RunStatsButton />}
            {data && <span className={styles.count}>{data.total.toLocaleString()} jobs</span>}
          </div>
        </div>
      </div>
      <FormError error={error} />
      {isPending && <Spinner />}
      {data && (
        <>
          <JobTable jobs={data.items} query={query} onSort={url.setSort} onOpen={url.openJob} />
          {data.items.length === 0 && <NoJobs />}
          <Pagination data={data} onPageChange={url.setPage} />
        </>
      )}
      {isDashboard && runStats.isOn && <RunStatsPanel />}
      {/* Two open dialogs would lock each other, so the job waits for the profile popup to close. */}
      {openJobId !== null && !profileDialog.isOn && (
        <JobPanel key={openJobId} id={openJobId} onClose={url.closeJob} />
      )}
    </section>
  );
}
