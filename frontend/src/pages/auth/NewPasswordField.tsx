import { PASSWORD_MIN_LENGTH } from '../../api/types';
import { TextField } from '../../components/TextField';

interface NewPasswordFieldProps {
  label: string;
  name: string;
}

export default function NewPasswordField({ label, name }: NewPasswordFieldProps) {
  return (
    <TextField
      label={label}
      name={name}
      type="password"
      autoComplete="new-password"
      minLength={PASSWORD_MIN_LENGTH}
      hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}
      required
    />
  );
}
