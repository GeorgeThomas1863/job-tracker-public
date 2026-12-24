import type { TextareaHTMLAttributes } from 'react';
import { Field, type FieldProps } from './Field';

type TextAreaProps = Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, 'id'> & FieldProps;

export function TextArea({ label, hint, className, rows = 4, ...props }: TextAreaProps) {
  return (
    <Field label={label} hint={hint} className={className}>
      {(control) => <textarea {...props} {...control} rows={rows} />}
    </Field>
  );
}
