import type { MatchProgress } from '../../api/types';
import styles from './runStats.module.css';

export function LastResult({ run }: { run: MatchProgress | null }) {
  if (!run?.finished_at) return null;
  return (
    <section className={styles.last}>
      <h3>Last result</h3>
      <p>
        ✓ {run.checked.toLocaleString()} jobs checked, {run.graded.toLocaleString()} graded
      </p>
      <small>finished {new Date(run.finished_at).toLocaleString()}</small>
    </section>
  );
}
