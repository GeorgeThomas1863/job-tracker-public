import { Link } from 'react-router';
import type { ForgotPasswordRequest } from '../../api/types';
import { Notice } from '../../components/Notice';
import { TextField } from '../../components/TextField';
import AuthLayout from './AuthLayout';
import SubmitForm from './SubmitForm';
import { useAuthRequest } from './useAuthRequest';

export default function ForgotPasswordPage() {
  const forgot = useAuthRequest<ForgotPasswordRequest>('/auth/forgot-password');
  return (
    <AuthLayout title="Forgot password">
      {forgot.isSuccess ? (
        <Notice>If an account uses that email, a reset link is on its way.</Notice>
      ) : (
        <SubmitForm
          submitLabel="Send reset link"
          busy={forgot.isPending}
          error={forgot.error}
          onSubmit={(fields) => forgot.mutate({ email: String(fields.get('email')) })}
        >
          <TextField label="Email" name="email" type="email" autoComplete="email" required />
        </SubmitForm>
      )}
      <nav>
        <Link to="/login">Log in</Link>
      </nav>
    </AuthLayout>
  );
}
