import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { findActiveRun, useRuns, useStartRun } from '../admin/useRuns';
import { useRunStats } from '../runStats/useRunStats';
import styles from './controls.module.css';

const EVERY_COMPANY = null;

export function RunAllButton() {
  const runStats = useRunStats();
  const { data: runs } = useRuns(1);
  const start = useStartRun(EVERY_COMPANY);
  return (
    <>
      <Button
        variant="green"
        className={styles.runAll}
        busy={start.isPending}
        disabled={!runs || Boolean(findActiveRun(runs.items))}
        onClick={() => start.mutate(undefined, { onSuccess: runStats.turnOn })}
      >
        Run ALL
      </Button>
      <FormError error={start.error} />
      <span className={styles.divider} />
    </>
  );
}
