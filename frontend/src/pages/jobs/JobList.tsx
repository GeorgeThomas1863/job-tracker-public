import { EmptyState } from '../../components/EmptyState';
import { FormError } from '../../components/FormError';
import { Pagination } from '../../components/Pagination';
import { Spinner } from '../../components/Spinner';
import { CollapsibleFilters } from './CollapsibleFilters';
import { JobFilters } from './JobFilters';
import { JobPanel } from './JobPanel';
import { JobsNotice } from './JobsNotice';
import { JobTable } from './JobTable';
import { useJobList } from './useJobs';
import { countActiveFilters, useJobUrl, type JobView } from './useJobUrl';

export function JobList({ view, title }: { view: JobView; title: string }) {
  const { query, openJobId, setFilters, setSort, setPage, openJob, closeJob } = useJobUrl(view);
  const { data, error, isFetching } = useJobList(query);
  return (
    <section>
      <h1>{title}</h1>
      <CollapsibleFilters activeCount={countActiveFilters(view, query)}>
        <JobFilters view={view} query={query} onChange={setFilters} />
      </CollapsibleFilters>
      <JobsNotice />
      <FormError error={error} />
      {isFetching && <Spinner />}
      {data && (
        <>
          <JobTable jobs={data.items} query={query} onSort={setSort} onOpen={openJob} />
          {data.items.length === 0 && <EmptyState title="No jobs match these filters" />}
          <Pagination data={data} onPageChange={setPage} />
        </>
      )}
      {openJobId !== null && <JobPanel key={openJobId} id={openJobId} onClose={closeJob} />}
    </section>
  );
}
