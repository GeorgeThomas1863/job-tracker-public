import styles from './Spinner.module.css';

interface SpinnerProps {
  label?: string;
}

export function Spinner({ label = 'Loading…' }: SpinnerProps) {
  return (
    <span role="status" className={styles.spinner}>
      <span className={styles.indicator} aria-hidden="true" />
      {label}
    </span>
  );
}
