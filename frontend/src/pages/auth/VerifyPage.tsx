import { Link, useSearchParams } from 'react-router';
import { homePath } from '../../session/homePath';
import { useCurrentUser } from '../../session/useCurrentUser';
import AuthLayout from './AuthLayout';
import NewVerificationLink from './NewVerificationLink';
import { useVerify } from './useVerify';
import VerificationStatus from './VerificationStatus';

export default function VerifyPage() {
  const [params] = useSearchParams();
  const token = params.get('token');
  const verification = useVerify(token);
  const { data: user } = useCurrentUser();
  return (
    <AuthLayout title="Verify email">
      <VerificationStatus
        token={token}
        isVerified={verification.isSuccess}
        error={verification.error}
      />
      {!verification.isSuccess && user && !user.is_verified && <NewVerificationLink />}
      {!verification.isSuccess && user === null && <p>Log in to get a new link.</p>}
      <nav>
        {user ? <Link to={homePath(user)}>Continue</Link> : <Link to="/login">Log in</Link>}
      </nav>
    </AuthLayout>
  );
}
