import { PROFILE_TEXT_MAX_LENGTH } from '../../api/types';
import { Checkbox } from '../../components/Checkbox';
import { TextField } from '../../components/TextField';
import CountryPicker from './CountryPicker';
import { FIELD_LABELS } from './profileValues';
import type { SectionProps } from './useProfileForm';

export default function LocationSection({ values, setField }: SectionProps) {
  return (
    <fieldset>
      <legend>Where</legend>
      <CountryPicker
        label={FIELD_LABELS.countries}
        chosen={values.countries}
        onChange={(codes) => setField('countries', codes)}
      />
      <Checkbox
        label={FIELD_LABELS.remote_only}
        checked={values.remote_only}
        onChange={(event) => setField('remote_only', event.target.checked)}
      />
      <TextField
        label={FIELD_LABELS.home_location}
        hint="Your city or region, used to judge how well a job's location suits you."
        maxLength={PROFILE_TEXT_MAX_LENGTH}
        value={values.home_location ?? ''}
        onChange={(event) => setField('home_location', event.target.value || null)}
      />
    </fieldset>
  );
}
