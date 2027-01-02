import { DistanceInputs } from '../../components/DistanceInputs';
import type { DistanceDraft } from '../../components/useDistanceForm';
import { ZipCodeCredit } from '../../components/ZipCodeCredit';
import ProfileNumberField from './ProfileNumberField';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

interface PlacePaySectionProps extends SectionProps {
  distance: DistanceDraft;
}

// Choosing a preset leaves the distance alone. Saving one fills it in for a user without a zip code.
export default function PlacePaySection({ distance, ...props }: PlacePaySectionProps) {
  return (
    <fieldset className={styles.section}>
      <legend>Location and pay</legend>
      <div className={styles.row}>
        <DistanceInputs values={distance.values} onChange={distance.change} />
      </div>
      <ProfileNumberField {...props} field="salary_min" />
      <ZipCodeCredit />
    </fieldset>
  );
}
