import { ApiError } from '../../api/client';
import { FlagPage } from './FlagPage';
import { LoginFail } from './LoginFail';
import { SitePasswordForm } from './SitePasswordForm';
import { useEnterSitePassword } from './useSiteAccess';

export default function SitePasswordPage() {
  const { mutate, reset, error, isPending } = useEnterSitePassword();
  const isWrongPassword = error instanceof ApiError && error.status === 401;
  if (isWrongPassword) return <LoginFail onRetry={reset} />;
  return (
    <FlagPage>
      <SitePasswordForm
        busy={isPending}
        error={error}
        onSubmit={(password) => mutate({ password })}
      />
    </FlagPage>
  );
}
