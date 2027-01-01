import styles from './runStats.module.css';

export function InfoGrid({ rows }: { rows: Record<string, string> }) {
  return (
    <dl className={styles.info}>
      {Object.entries(rows).map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
