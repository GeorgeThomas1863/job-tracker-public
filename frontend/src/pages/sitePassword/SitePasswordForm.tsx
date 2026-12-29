import type { FormEvent } from 'react';
import { FormError } from '../../components/FormError';
import { PasswordInput } from './PasswordInput';
import styles from './SitePasswordPage.module.css';

const INPUT_ID = 'site-password';

interface SitePasswordFormProps {
  busy: boolean;
  error: Error | null;
  onSubmit: (password: string) => void;
}

export function SitePasswordForm({ busy, error, onSubmit }: SitePasswordFormProps) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit(String(new FormData(event.currentTarget).get('password')));
  }

  return (
    <form className={styles.card} onSubmit={submit}>
      <label htmlFor={INPUT_ID} className={styles.title}>
        Welcome to the Job Scraper 3000
      </label>
      <PasswordInput id={INPUT_ID} name="password" autoComplete="current-password" required />
      <button type="submit" disabled={busy}>
        Submit
      </button>
      <FormError error={error} />
    </form>
  );
}
