import { useState, type FormEvent } from 'react';
import { FormError } from '../../components/FormError';
import { EyeIcon } from './EyeIcon';
import styles from './SitePasswordPage.module.css';

const INPUT_ID = 'site-password';

interface SitePasswordFormProps {
  busy: boolean;
  error: Error | null;
  onSubmit: (password: string) => void;
}

export function SitePasswordForm({ busy, error, onSubmit }: SitePasswordFormProps) {
  const [isVisible, setIsVisible] = useState(false);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit(String(new FormData(event.currentTarget).get('password')));
  }

  return (
    <form className={styles.card} onSubmit={submit}>
      <label htmlFor={INPUT_ID} className={styles.label}>
        Welcome to the Job Finder 5000
      </label>
      <div className={styles.field}>
        <input
          id={INPUT_ID}
          name="password"
          type={isVisible ? 'text' : 'password'}
          autoComplete="current-password"
          className={styles.input}
          required
        />
        <button
          type="button"
          aria-label={isVisible ? 'Hide password' : 'Show password'}
          className={styles.toggle}
          onClick={() => setIsVisible(!isVisible)}
        >
          <EyeIcon isOpen={isVisible} />
        </button>
      </div>
      <button type="submit" className={styles.submit} disabled={busy}>
        Submit
      </button>
      <FormError error={error} />
    </form>
  );
}
