import { Notice } from '../../components/Notice';
import { TextField } from '../../components/TextField';
import NewPasswordField from '../auth/NewPasswordField';
import SubmitForm from '../auth/SubmitForm';
import { useChangePassword } from './useChangePassword';

export default function ChangePasswordForm() {
  const change = useChangePassword();
  return (
    <>
      <SubmitForm
        submitLabel="Change password"
        busy={change.isPending}
        error={change.error}
        onSubmit={(fields, form) =>
          change.mutate(
            {
              current_password: String(fields.get('current_password')),
              new_password: String(fields.get('new_password')),
            },
            { onSuccess: () => form.reset() },
          )
        }
      >
        <TextField
          label="Current password"
          name="current_password"
          type="password"
          autoComplete="current-password"
          required
        />
        <NewPasswordField label="New password" name="new_password" />
      </SubmitForm>
      {change.isSuccess && (
        <Notice tone="success">Password changed. Other sessions have ended.</Notice>
      )}
    </>
  );
}
