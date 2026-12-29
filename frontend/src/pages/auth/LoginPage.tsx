import { Link } from 'react-router';
import type { LoginRequest } from '../../api/types';
import { Field } from '../../components/Field';
import { TextField } from '../../components/TextField';
import { PasswordInput } from '../sitePassword/PasswordInput';
import AuthLayout from './AuthLayout';
import SubmitForm from './SubmitForm';
import { useAuthenticate } from './useAuthRequest';

export default function LoginPage() {
  const login = useAuthenticate<LoginRequest>('/auth/login');
  return (
    <AuthLayout title="Log in">
      <SubmitForm
        submitLabel="Log in"
        busy={login.isPending}
        error={login.error}
        onSubmit={(fields) =>
          login.mutate({
            identifier: String(fields.get('identifier')),
            password: String(fields.get('password')),
          })
        }
      >
        <TextField label="Email or username" name="identifier" autoComplete="username" required />
        <Field label="Password">
          {(control) => (
            <PasswordInput {...control} name="password" autoComplete="current-password" required />
          )}
        </Field>
      </SubmitForm>
      <nav>
        <span>
          No account yet? <Link to="/signup">Sign up</Link>
        </span>
        <Link to="/forgot-password">Forgot password?</Link>
      </nav>
    </AuthLayout>
  );
}
