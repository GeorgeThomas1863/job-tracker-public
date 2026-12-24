import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { Spinner } from '../../components/Spinner';

interface VerificationStatusProps {
  token: string | null;
  isVerified: boolean;
  error: Error | null;
}

export default function VerificationStatus({ token, isVerified, error }: VerificationStatusProps) {
  if (!token) return <FormError error="This verification link is missing its code." />;
  if (isVerified)
    return (
      <Notice tone="success">
        Email verified. You can now use resume drafting and job scoring.
      </Notice>
    );
  if (!error) return <Spinner label="Verifying your email…" />;
  return (
    <>
      <FormError error={error} />
      <p>A verification link works once and expires after 24 hours.</p>
    </>
  );
}
