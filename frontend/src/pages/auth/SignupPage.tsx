import { Link } from 'react-router';
import {
  PASSWORD_MIN_LENGTH,
  USERNAME_MAX_LENGTH,
  USERNAME_MIN_LENGTH,
  USERNAME_PATTERN,
  type SignupRequest,
} from '../../api/types';
import { Field } from '../../components/Field';
import { TextField } from '../../components/TextField';
import { PasswordInput } from '../sitePassword/PasswordInput';
import AuthLayout from './AuthLayout';
import SubmitForm from './SubmitForm';
import { useAuthenticate } from './useAuthRequest';

export default function SignupPage() {
  const signup = useAuthenticate<SignupRequest>('/auth/signup');
  return (
    <AuthLayout title="Sign up">
      <SubmitForm
        submitLabel="Sign up"
        busy={signup.isPending}
        error={signup.error}
        onSubmit={(fields) =>
          signup.mutate({
            email: String(fields.get('email')),
            username: String(fields.get('username')),
            password: String(fields.get('password')),
          })
        }
      >
        <TextField label="Email" name="email" type="email" autoComplete="email" required />
        <TextField
          label="Username"
          name="username"
          autoComplete="username"
          minLength={USERNAME_MIN_LENGTH}
          maxLength={USERNAME_MAX_LENGTH}
          pattern={USERNAME_PATTERN}
          hint="Letters, numbers, underscores and hyphens."
          required
        />
        <Field label="Password" hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}>
          {(control) => (
            <PasswordInput
              {...control}
              name="password"
              autoComplete="new-password"
              minLength={PASSWORD_MIN_LENGTH}
              required
            />
          )}
        </Field>
      </SubmitForm>
      <nav>
        <span>
          Already have an account? <Link to="/login">Log in</Link>
        </span>
      </nav>
    </AuthLayout>
  );
}
