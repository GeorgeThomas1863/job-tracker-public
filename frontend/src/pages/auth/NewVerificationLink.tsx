import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { useResendVerification, VERIFICATION_SENT } from '../../session/useResendVerification';

export default function NewVerificationLink() {
  const resend = useResendVerification();
  if (resend.isSuccess) return <Notice tone="success">{VERIFICATION_SENT}</Notice>;
  return (
    <>
      <Button busy={resend.isPending} onClick={() => resend.mutate()}>
        Send a new verification link
      </Button>
      <FormError error={resend.error} />
    </>
  );
}
