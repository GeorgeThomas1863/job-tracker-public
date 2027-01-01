import { Button } from '../../components/Button';
import { useJobSummary } from '../jobs/useJobs';
import { useRunStats } from './useRunStats';
import styles from './runStats.module.css';

export function RunStatsButton() {
  const panel = useRunStats();
  const { data: summary } = useJobSummary();
  return (
    <Button
      variant="secondary"
      className={summary?.is_matching ? styles.runningButton : ''}
      aria-expanded={panel.isOn}
      onClick={() => (panel.isOn ? panel.turnOff() : panel.turnOn())}
    >
      View Run Stats
    </Button>
  );
}
