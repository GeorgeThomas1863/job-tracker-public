import { MAX_RADIUS_MILES, MIN_RADIUS_MILES, type DistanceFields } from '../api/types';
import { Checkbox } from './Checkbox';
import { TextField } from './TextField';

interface DistanceInputsProps {
  values: DistanceFields;
  onChange: (changes: Partial<DistanceFields>) => void;
}

export function DistanceInputs({ values, onChange }: DistanceInputsProps) {
  return (
    <>
      <TextField
        label="Zip code"
        inputMode="numeric"
        pattern="[0-9]{5}"
        maxLength={5}
        value={values.zip_code ?? ''}
        onChange={(event) => onChange({ zip_code: event.target.value })}
      />
      <TextField
        label="Miles"
        type="number"
        // Without a zip code the miles are not sent, so a bad number there must not block saving.
        min={values.zip_code ? MIN_RADIUS_MILES : undefined}
        max={values.zip_code ? MAX_RADIUS_MILES : undefined}
        step={1}
        required={Boolean(values.zip_code)}
        value={values.radius_miles ?? ''}
        onChange={(event) =>
          onChange({ radius_miles: event.target.value === '' ? null : Number(event.target.value) })
        }
      />
      <Checkbox
        label="Include remote jobs"
        checked={values.include_remote}
        onChange={(event) => onChange({ include_remote: event.target.checked })}
      />
    </>
  );
}
