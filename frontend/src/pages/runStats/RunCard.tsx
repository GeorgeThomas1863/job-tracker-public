import type { ReactNode } from 'react';
import styles from './runStats.module.css';

const STATE_LABELS = {
  idle: 'Idle',
  running: 'Running',
  done: 'Done',
  error: 'Error',
  stopped: 'Stopped',
};
export type CardState = keyof typeof STATE_LABELS;

interface RunCardProps {
  title: string;
  state: CardState;
  children?: ReactNode;
}

export function RunCard({ title, state, children }: RunCardProps) {
  return (
    <details className={`${styles.card} ${styles[state]}`} open={state !== 'idle'}>
      <summary>
        {title} <span className={styles.badge}>{STATE_LABELS[state]}</span>
      </summary>
      <div className={styles.body}>{children}</div>
    </details>
  );
}
