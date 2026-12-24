import type { Run } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useStopRun } from './useRuns';

export function StopRunButton({ run }: { run: Run }) {
  const stop = useStopRun(run.id);
  return (
    <>
      <Button
        variant="danger"
        busy={stop.isPending}
        disabled={run.status === 'stopping'}
        onClick={() => stop.mutate()}
      >
        Stop run
      </Button>
      <FormError error={stop.error} />
    </>
  );
}
