import type { Company } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { CompanyTestResult } from './CompanyTestResult';
import { useTestCompany, useUpdateCompany } from './useCompanies';
import styles from './admin.module.css';

export function CompanyActions({
  company,
  onEdit,
}: {
  company: Company;
  onEdit: (company: Company) => void;
}) {
  const toggle = useUpdateCompany(company.id);
  const test = useTestCompany(company.id);
  return (
    <>
      <div className={styles.actions}>
        <Button variant="secondary" onClick={() => onEdit(company)}>
          Edit
        </Button>
        <Button
          variant="secondary"
          busy={toggle.isPending}
          onClick={() => toggle.mutate({ is_active: !company.is_active })}
        >
          {company.is_active ? 'Turn off' : 'Turn on'}
        </Button>
        <Button variant="secondary" busy={test.isPending} onClick={() => test.mutate()}>
          Test
        </Button>
      </div>
      <FormError error={toggle.error} />
      <FormError error={test.error} />
      {test.isPending && <p role="status">Testing…</p>}
      {test.data && <CompanyTestResult result={test.data} />}
    </>
  );
}
