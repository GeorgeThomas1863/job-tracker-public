import { useRef } from 'react';
import AboutSection from './AboutSection';
import PreferencesSection from './PreferencesSection';
import type { SectionProps } from './useProfileForm';
import styles from './ProfileDialog.module.css';

export default function MoreDetails(props: SectionProps) {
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
      <div className={styles.fields}>
        <AboutSection {...props} />
        <PreferencesSection {...props} />
      </div>
    </details>
  );
}
