import type { BoardResult } from '../../api/types';
import { FormError } from '../../components/FormError';
import { StatusBadge } from '../../components/StatusBadge';
import { RelativeDate } from '../../components/RelativeDate';

export function LastResult({ result }: { result: BoardResult | null }) {
  if (!result) return 'Never run';
  return (
    <>
      <StatusBadge status={result.status} />
      <p>
        {result.jobs_found} jobs, <RelativeDate value={result.finished_at} />
      </p>
      <FormError error={result.error} />
    </>
  );
}
