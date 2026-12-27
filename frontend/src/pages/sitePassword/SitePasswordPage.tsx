import { ApiError } from '../../api/client';
import { LoginFail } from './LoginFail';
import { SitePasswordForm } from './SitePasswordForm';
import { useEnterSitePassword } from './useSiteAccess';
import '@fontsource-variable/roboto-condensed';
import styles from './SitePasswordPage.module.css';

export default function SitePasswordPage() {
  const { mutate, reset, error, isPending } = useEnterSitePassword();
  const isWrongPassword = error instanceof ApiError && error.status === 401;
  if (isWrongPassword) return <LoginFail onRetry={reset} />;
  return (
    <main className={`${styles.page} ${styles.picture}`}>
      <SitePasswordForm
        busy={isPending}
        error={error}
        onSubmit={(password) => mutate({ password })}
      />
    </main>
  );
}
