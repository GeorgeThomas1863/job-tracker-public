import { DistanceInputs } from '../../components/DistanceInputs';
import type { DistanceDraft } from '../../components/useDistanceForm';
import { ZipCodeCredit } from '../../components/ZipCodeCredit';
import ProfileNumberField from './ProfileNumberField';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

interface PlacePaySectionProps extends SectionProps {
  distance: DistanceDraft;
  isPayLocked: boolean;
}

// The distance is always the user's own, even on a preset. The pay belongs to the preset.
export default function PlacePaySection({ distance, isPayLocked, ...props }: PlacePaySectionProps) {
  return (
    <fieldset className={styles.section}>
      <legend>Location and pay</legend>
      <div className={styles.row}>
        <DistanceInputs values={distance.values} onChange={distance.change} />
      </div>
      <fieldset disabled={isPayLocked}>
        <ProfileNumberField {...props} field="salary_min" />
      </fieldset>
      <ZipCodeCredit />
    </fieldset>
  );
}
