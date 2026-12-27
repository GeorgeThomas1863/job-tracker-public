import styles from './SitePasswordPage.module.css';

export function LoginFail({ onRetry }: { onRetry: () => void }) {
  return (
    <main className={styles.page} role="alert">
      <button type="button" className={styles.fail} onClick={onRetry}>
        LOGIN FAIL
      </button>
      <button type="button" className={styles.fail} onClick={onRetry}>
        [401 ERROR]
      </button>
    </main>
  );
}
