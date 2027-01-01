import { FormError } from '../../components/FormError';
import { useCurrentUser } from '../../session/useCurrentUser';
import { useJobSummary } from '../jobs/useJobs';
import { LastResult } from './LastResult';
import { MatchCards } from './MatchCards';
import { ScrapeCard } from './ScrapeCard';
import { useRunStats } from './useRunStats';
import styles from './runStats.module.css';

// Not a dialog: the job list stays usable while it is open.
export function RunStatsPanel() {
  const panel = useRunStats();
  const { data: user } = useCurrentUser();
  const { data: summary, error } = useJobSummary({ isWatched: true });
  return (
    <aside className={styles.panel} aria-label="Run Stats">
      <header className={styles.header}>
        <h2>Run Stats</h2>
        <button type="button" aria-label="Close Run Stats" onClick={() => panel.turnOff()}>
          ×
        </button>
      </header>
      <div className={styles.cards}>
        <FormError error={error} />
        {user?.is_admin && <ScrapeCard />}
        {summary && (
          <>
            <MatchCards summary={summary} />
            <LastResult run={summary.run} />
          </>
        )}
      </div>
    </aside>
  );
}
