import { useState } from 'react';
import type { Company, CompanyQuery } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Spinner } from '../../components/Spinner';
import { usePresets } from '../profile/useProfile';
import { CompanyBrowser } from './CompanyBrowser';
import { CompanyDialog } from './CompanyDialog';
import { PresetSidebar } from './PresetSidebar';
import { useCompanies } from './useCompanies';
import styles from './admin.module.css';

const EVERY_COMPANY: CompanyQuery = { page: 1 };

export default function CompaniesPage() {
  const [query, setQuery] = useState(EVERY_COMPANY);
  const [edited, setEdited] = useState<Company | 'new' | null>(null);
  const { data: presets, error } = usePresets();
  const { data: everyCompany } = useCompanies(EVERY_COMPANY);
  // Old presets are not shown after a failed refresh: the warnings depend on their company counts.
  if (error) return <FormError error={error} />;
  if (!presets) return <Spinner />;
  return (
    <section>
      <h1>Companies</h1>
      <Button onClick={() => setEdited('new')}>Add company</Button>
      <div className={styles.split}>
        <PresetSidebar
          presets={presets}
          chosenId={query.preset_id}
          companyTotal={everyCompany?.total}
          onChoose={(preset_id) => setQuery({ ...query, preset_id, on_preset: undefined, page: 1 })}
        />
        <CompanyBrowser query={query} presets={presets} onQuery={setQuery} onEdit={setEdited} />
      </div>
      {edited && (
        <CompanyDialog
          company={edited === 'new' ? undefined : edited}
          presets={presets}
          onClose={() => setEdited(null)}
        />
      )}
    </section>
  );
}
