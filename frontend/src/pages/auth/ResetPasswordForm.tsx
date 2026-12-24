import { Notice } from '../../components/Notice';
import NewPasswordField from './NewPasswordField';
import SubmitForm from './SubmitForm';
import { useResetPassword } from './useResetPassword';

export default function ResetPasswordForm({ token }: { token: string }) {
  const reset = useResetPassword();
  if (reset.isSuccess)
    return <Notice tone="success">Password changed. Log in with your new password.</Notice>;
  return (
    <SubmitForm
      submitLabel="Reset password"
      busy={reset.isPending}
      error={reset.error}
      onSubmit={(fields) => reset.mutate({ token, password: String(fields.get('password')) })}
    >
      <NewPasswordField label="New password" name="password" />
    </SubmitForm>
  );
}
