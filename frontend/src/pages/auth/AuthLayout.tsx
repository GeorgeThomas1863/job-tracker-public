import type { ReactNode } from 'react';
import { APP_NAME } from '../../components/appName';
import styles from './AuthLayout.module.css';

interface AuthLayoutProps {
  title: string;
  children: ReactNode;
}

export default function AuthLayout({ title, children }: AuthLayoutProps) {
  return (
    <main className={styles.layout}>
      <p className={styles.brand}>{APP_NAME}</p>
      <div className={styles.box}>
        <h1>{title}</h1>
        {children}
      </div>
    </main>
  );
}
