import type { SelectHTMLAttributes } from 'react';
import { Field, type FieldProps } from './Field';

interface SelectOption {
  value: string;
  label: string;
}
type SelectFieldProps = Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> &
  FieldProps & { options: readonly SelectOption[] };

export function SelectField({ label, hint, className, options, ...props }: SelectFieldProps) {
  return (
    <Field label={label} hint={hint} className={className}>
      {(control) => (
        <select {...props} {...control}>
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
