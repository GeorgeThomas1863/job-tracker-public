import { useId, type ReactNode } from 'react';
import styles from './Field.module.css';

export interface FieldProps {
  label: string;
  hint?: string;
}

interface ControlProps {
  id: string;
  'aria-describedby': string | undefined;
}

export function Field({
  label,
  hint,
  className = '',
  isChoice = false,
  children,
}: FieldProps & {
  className?: string;
  // A choice, such as a checkbox, sits inside its label.
  isChoice?: boolean;
  children: (control: ControlProps) => ReactNode;
}) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const control = children({ id, 'aria-describedby': hintId });
  return (
    <div className={`${isChoice ? styles.choice : styles.field} ${className}`}>
      {isChoice ? (
        <label htmlFor={id}>
          {control}
          {label}
        </label>
      ) : (
        <>
          <label htmlFor={id}>{label}</label>
          {control}
        </>
      )}
      {hint && <small id={hintId}>{hint}</small>}
    </div>
  );
}
