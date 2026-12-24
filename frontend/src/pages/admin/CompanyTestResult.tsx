import type { CompanyTestResponse } from '../../api/types';
import { FormError } from '../../components/FormError';

export function CompanyTestResult({ result }: { result: CompanyTestResponse }) {
  return (
    <div role="status">
      <p>
        Jobs found: {result.jobs_found}
        {!result.is_complete && ' (incomplete list)'}
      </p>
      <ul>
        {result.sample_titles.map((title, index) => (
          <li key={index}>{title}</li>
        ))}
      </ul>
      <FormError error={result.error} />
    </div>
  );
}
