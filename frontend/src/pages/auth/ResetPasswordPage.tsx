import { Link, useSearchParams } from 'react-router';
import { FormError } from '../../components/FormError';
import AuthLayout from './AuthLayout';
import ResetPasswordForm from './ResetPasswordForm';

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get('token');
  return (
    <AuthLayout title="Reset password">
      {token ? (
        <ResetPasswordForm token={token} />
      ) : (
        <FormError error="This reset link is missing its code. Request a new link." />
      )}
      <nav>
        <Link to="/forgot-password">Request a new reset link</Link>
        <Link to="/login">Log in</Link>
      </nav>
    </AuthLayout>
  );
}
