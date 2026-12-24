import styles from './FormError.module.css';

interface FormErrorProps {
  error?: string | Error | null;
  id?: string;
}

export function FormError({ error, id }: FormErrorProps) {
  if (!error) return null;
  return (
    <p id={id} role="alert" className={styles.error}>
      {error instanceof Error ? error.message : error}
    </p>
  );
}
