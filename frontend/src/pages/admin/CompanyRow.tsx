import { PLATFORM_LABELS } from '../../api/labels';
import type { Company } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { COMPANY_COLUMNS } from './companyColumns';
import { CompanyTestResult } from './CompanyTestResult';
import { LastResult } from './LastResult';
import { useSetCompanyActive, useTestCompany } from './useCompanies';
import styles from './admin.module.css';

export function CompanyRow({
  company,
  onEdit,
}: {
  company: Company;
  onEdit: (company: Company) => void;
}) {
  const toggle = useSetCompanyActive(company.id);
  const test = useTestCompany(company.id);
  return (
    <tr>
      <td data-label={COMPANY_COLUMNS.name}>{company.name}</td>
      <td data-label={COMPANY_COLUMNS.platform}>{PLATFORM_LABELS[company.platform]}</td>
      <td data-label={COMPANY_COLUMNS.boardId}>{company.board_id}</td>
      <td data-label={COMPANY_COLUMNS.active}>{company.is_active ? 'On' : 'Off'}</td>
      <td data-label={COMPANY_COLUMNS.lastResult}>
        <LastResult result={company.last_run} />
      </td>
      <td data-label={COMPANY_COLUMNS.actions}>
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
      </td>
    </tr>
  );
}
