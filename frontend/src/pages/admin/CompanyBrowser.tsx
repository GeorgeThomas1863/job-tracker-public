import { useEffect } from 'react';
import type { Company, CompanyFilterValues, CompanyQuery, Preset } from '../../api/types';
import { EmptyState } from '../../components/EmptyState';
import { FormError } from '../../components/FormError';
import { Pagination } from '../../components/Pagination';
import { Spinner } from '../../components/Spinner';
import { CompanyFilters } from './CompanyFilters';
import { CompanyTable } from './CompanyTable';
import { PresetToolbar } from './PresetToolbar';
import { readPresetView } from './presetView';
import { useCompanies } from './useCompanies';

interface CompanyBrowserProps {
  query: CompanyQuery;
  presets: readonly Preset[];
  onQuery: (query: CompanyQuery) => void;
  onEdit: (company: Company) => void;
}

export function CompanyBrowser({ query, presets, onQuery, onEdit }: CompanyBrowserProps) {
  const { data, error, isFetching, isPlaceholderData } = useCompanies(query);
  const view = readPresetView(query, presets);
  const filters: CompanyFilterValues = {
    search: query.search,
    platform: query.platform,
    is_active: query.is_active,
  };
  const changeQuery = (changes: CompanyQuery) => onQuery({ ...query, page: 1, ...changes });
  // Removing companies from a preset can leave the open page past the last one.
  const isPastEnd = data !== undefined && data.page > 1 && data.items.length === 0;
  useEffect(() => {
    if (isPastEnd && !isPlaceholderData) onQuery({ ...query, page: 1 });
  }, [isPastEnd, isPlaceholderData, onQuery, query]);
  return (
    <div>
      {view && (
        <PresetToolbar
          key={view.preset.id}
          view={view}
          filters={filters}
          matchCount={isPlaceholderData ? undefined : data?.total}
          onView={(on_preset) => changeQuery({ on_preset })}
        />
      )}
      <CompanyFilters filters={filters} onChange={changeQuery} />
      <FormError error={error} />
      {isFetching && <Spinner />}
      {data && (
        // The last view's rows stay up while the next load, and their buttons would do the wrong thing.
        <div inert={isPlaceholderData}>
          <CompanyTable companies={data.items} presets={presets} view={view} onEdit={onEdit} />
          {data.items.length === 0 && <EmptyState title="No companies found" />}
          <Pagination data={data} onPageChange={(page) => changeQuery({ page })} />
        </div>
      )}
    </div>
  );
}
