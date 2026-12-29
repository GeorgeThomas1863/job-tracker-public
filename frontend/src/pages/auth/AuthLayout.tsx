import type { ReactNode } from 'react';
import { FlagPage } from '../sitePassword/FlagPage';
import cardStyles from '../sitePassword/SitePasswordPage.module.css';
import styles from './AuthLayout.module.css';

interface AuthLayoutProps {
  title: string;
  children: ReactNode;
}

export default function AuthLayout({ title, children }: AuthLayoutProps) {
  return (
    <FlagPage>
      <div className={`${cardStyles.card} ${styles.box}`}>
        <h1 className={cardStyles.title}>{title}</h1>
        {children}
      </div>
    </FlagPage>
  );
}
