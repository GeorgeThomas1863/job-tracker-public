import { useState, type InputHTMLAttributes } from 'react';
import { EyeIcon } from './EyeIcon';
import styles from './SitePasswordPage.module.css';

export function PasswordInput(props: Omit<InputHTMLAttributes<HTMLInputElement>, 'type'>) {
  const [isVisible, setIsVisible] = useState(false);
  return (
    <div className={styles.password}>
      <input {...props} type={isVisible ? 'text' : 'password'} />
      <button
        type="button"
        aria-label={isVisible ? 'Hide password' : 'Show password'}
        className={styles.toggle}
        onClick={() => setIsVisible(!isVisible)}
      >
        <EyeIcon isOpen={isVisible} />
      </button>
    </div>
  );
}
