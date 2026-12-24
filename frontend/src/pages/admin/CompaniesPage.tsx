import { useState } from 'react';
import type { Company, CompanyQuery } from '../../api/types';
import { Button } from '../../components/Button';
import { EmptyState } from '../../components/EmptyState';
import { FormError } from '../../components/FormError';
import { Pagination } from '../../components/Pagination';
import { Spinner } from '../../components/Spinner';
import { CompanyDialog } from './CompanyDialog';
import { CompanyFilters } from './CompanyFilters';
import { CompanyTable } from './CompanyTable';
import { useCompanies } from './useCompanies';

export default function CompaniesPage() {
  const [query, setQuery] = useState<CompanyQuery>({ page: 1 });
  const [edited, setEdited] = useState<Company | 'new' | null>(null);
  const { data, error, isFetching } = useCompanies(query);
  return (
    <section>
      <h1>Companies</h1>
      <Button onClick={() => setEdited('new')}>Add company</Button>
      <CompanyFilters
        query={query}
        onChange={(changes) => setQuery({ ...query, ...changes, page: 1 })}
      />
      <FormError error={error} />
      {isFetching && <Spinner />}
      {data && (
        <>
          <CompanyTable companies={data.items} onEdit={setEdited} />
          {data.items.length === 0 && <EmptyState title="No companies found" />}
          <Pagination data={data} onPageChange={(page) => setQuery({ ...query, page })} />
        </>
      )}
      {edited && (
        <CompanyDialog
          company={edited === 'new' ? undefined : edited}
          onClose={() => setEdited(null)}
        />
      )}
    </section>
  );
}
