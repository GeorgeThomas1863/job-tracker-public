import type { Company } from '../../api/types';
import { ColumnHeadings } from '../../components/ColumnHeadings';
import { COMPANY_COLUMNS } from './companyColumns';
import { CompanyRow, type CompanyRowProps } from './CompanyRow';

type CompanyTableProps = Omit<CompanyRowProps, 'company'> & { companies: Company[] };

export function CompanyTable({ companies, ...rowProps }: CompanyTableProps) {
  return (
    <table className="responsive">
      <ColumnHeadings columns={COMPANY_COLUMNS} />
      <tbody>
        {companies.map((company) => (
          <CompanyRow key={company.id} company={company} {...rowProps} />
        ))}
      </tbody>
    </table>
  );
}
