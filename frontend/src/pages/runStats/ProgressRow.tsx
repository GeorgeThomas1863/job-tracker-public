import styles from './runStats.module.css';

interface ProgressRowProps {
  label: string;
  done: number;
  total: number;
}

export function ProgressRow({ label, done, total }: ProgressRowProps) {
  const percent = total === 0 ? 0 : Math.floor((100 * done) / total);
  return (
    <div className={styles.progress}>
      <progress aria-label={label} value={done} max={Math.max(1, total)} />
      <span>
        {done.toLocaleString()}/{total.toLocaleString()} · {percent}%
      </span>
    </div>
  );
}
