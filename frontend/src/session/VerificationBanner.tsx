import { Button } from '../components/Button';
import { FormError } from '../components/FormError';
import { Notice } from '../components/Notice';
import { useCurrentUser } from './useCurrentUser';
import { useResendVerification, VERIFICATION_SENT } from './useResendVerification';
import styles from './VerificationBanner.module.css';

export function VerificationBanner() {
  const { data: user } = useCurrentUser();
  const resend = useResendVerification();
  if (!user || user.is_verified) return null;
  return (
    <Notice tone="warning">
      <div className={styles.banner}>
        <span>Verify your email to start matching jobs.</span>
        <Button variant="secondary" busy={resend.isPending} onClick={() => resend.mutate()}>
          Resend verification email
        </Button>
      </div>
      {resend.isSuccess && <p>{VERIFICATION_SENT}</p>}
      <FormError error={resend.error} />
    </Notice>
  );
}
