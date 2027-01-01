import { Button } from './Button';
import { DistanceInputs } from './DistanceInputs';
import { FormError } from './FormError';
import { useDistanceForm } from './useDistanceForm';
import { ZipCodeCredit } from './ZipCodeCredit';
import styles from './DistanceForm.module.css';

export function DistanceForm() {
  const { profile, values, change, submit, save, isChanging } = useDistanceForm();
  return (
    <form
      className={styles.form}
      aria-label="Distance"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <fieldset className={styles.fields} disabled={isChanging || !profile.data}>
        <DistanceInputs values={values} onChange={change} />
        <Button type="submit" variant="secondary" busy={save.isPending} disabled={isChanging}>
          Save
        </Button>
        {save.isSuccess && <p role="status">Distance saved.</p>}
        <ZipCodeCredit />
      </fieldset>
      {profile.data?.remote_only && (
        <p>Remote jobs only is on. The distance filter does nothing.</p>
      )}
      <FormError error={save.error ?? profile.error} />
    </form>
  );
}
