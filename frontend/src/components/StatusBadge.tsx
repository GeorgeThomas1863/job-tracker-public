import { BOARD_STATUS_LABELS, RUN_STATUS_LABELS, STATUS_LABELS } from '../api/labels';
import type { BoardStatus, JobStatus, RunStatus } from '../api/types';
import styles from './StatusBadge.module.css';

interface StatusBadgeProps {
  status: JobStatus | RunStatus | BoardStatus | null;
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const labels = { ...STATUS_LABELS, ...RUN_STATUS_LABELS, ...BOARD_STATUS_LABELS };
  return <span className={styles.badge}>{status === null ? 'None' : labels[status]}</span>;
}
