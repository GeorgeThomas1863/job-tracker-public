import type { Company } from '../../api/types';
import { ColumnHeadings } from '../../components/ColumnHeadings';
import { COMPANY_COLUMNS } from './companyColumns';
import { CompanyRow } from './CompanyRow';

export function CompanyTable({
  companies,
  onEdit,
}: {
  companies: Company[];
  onEdit: (company: Company) => void;
}) {
  return (
    <table className="responsive">
      <ColumnHeadings columns={COMPANY_COLUMNS} />
      <tbody>
        {companies.map((company) => (
          <CompanyRow key={company.id} company={company} onEdit={onEdit} />
        ))}
      </tbody>
    </table>
  );
}
