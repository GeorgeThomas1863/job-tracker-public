import { MAX_RADIUS_MILES, MIN_RADIUS_MILES } from '../api/types';
import { Checkbox } from './Checkbox';
import { Button } from './Button';
import { FormError } from './FormError';
import { TextField } from './TextField';
import { useDistanceForm } from './useDistanceForm';
import styles from './DistanceForm.module.css';

export function DistanceForm() {
  const { profile, values, change, submit, save, isChanging } = useDistanceForm();
  return (
    <form
      className={styles.form}
      aria-label="Distance"
      // Without a zip code the miles are not sent, so a bad number there must not block clearing.
      noValidate={!values.zip_code}
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <fieldset className={styles.fields} disabled={isChanging || !profile.data}>
        <legend>Distance</legend>
        <TextField
          label="Zip code"
          inputMode="numeric"
          pattern="[0-9]{5}"
          maxLength={5}
          value={values.zip_code ?? ''}
          onChange={(event) => change({ zip_code: event.target.value })}
        />
        <TextField
          label="Miles"
          type="number"
          min={MIN_RADIUS_MILES}
          max={MAX_RADIUS_MILES}
          step={1}
          required={Boolean(values.zip_code)}
          value={values.radius_miles ?? ''}
          onChange={(event) =>
            change({ radius_miles: event.target.value === '' ? null : Number(event.target.value) })
          }
        />
        <Checkbox
          label="Include remote jobs"
          checked={values.include_remote}
          onChange={(event) => change({ include_remote: event.target.checked })}
        />
        <Button type="submit" busy={save.isPending} disabled={isChanging}>
          Save
        </Button>
      </fieldset>
      {profile.data?.remote_only && (
        <p>Remote jobs only is on. The distance filter does nothing.</p>
      )}
      <FormError error={save.error ?? profile.error} />
      {save.isSuccess && <p role="status">Distance saved.</p>}
      <small>
        <a href="https://www.geonames.org">Zip codes from GeoNames</a>
      </small>
    </form>
  );
}
