import type { InputHTMLAttributes } from 'react';
import { Field, type FieldProps } from './Field';

export type TextFieldProps = Omit<InputHTMLAttributes<HTMLInputElement>, 'id'> & FieldProps;

export function TextField({ label, hint, className, ...props }: TextFieldProps) {
  return (
    <Field label={label} hint={hint} className={className}>
      {(control) => <input {...props} {...control} />}
    </Field>
  );
}
