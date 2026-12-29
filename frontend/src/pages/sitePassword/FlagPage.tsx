import type { ReactNode } from 'react';
import '@fontsource-variable/roboto-condensed';
import styles from './SitePasswordPage.module.css';

export function FlagPage({ children }: { children: ReactNode }) {
  return <main className={`${styles.page} ${styles.picture}`}>{children}</main>;
}
