import type { InputHTMLAttributes } from 'react';
import { Field, type FieldProps } from './Field';

type CheckboxProps = Omit<InputHTMLAttributes<HTMLInputElement>, 'id' | 'type'> & FieldProps;

export function Checkbox({ label, hint, className, ...props }: CheckboxProps) {
  return (
    <Field label={label} hint={hint} className={className} isChoice>
      {(control) => <input {...props} {...control} type="checkbox" />}
    </Field>
  );
}
