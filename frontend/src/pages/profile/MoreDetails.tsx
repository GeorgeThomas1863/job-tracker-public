import { useRef } from 'react';
import AboutSection from './AboutSection';
import PreferencesSection from './PreferencesSection';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

export default function MoreDetails({ isLocked, ...props }: SectionProps & { isLocked: boolean }) {
  const details = useRef<HTMLDetailsElement>(null);
  return (
    <details
      ref={details}
      className={styles.more}
      // A closed section would hide the field that stops the form from saving.
      onInvalidCapture={() => {
        if (details.current) details.current.open = true;
      }}
    >
      <summary>More details (optional)</summary>
      <fieldset className={styles.fields} disabled={isLocked}>
        <AboutSection {...props} />
        <PreferencesSection {...props} />
      </fieldset>
    </details>
  );
}
