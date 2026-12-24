import { NavLink, Outlet } from 'react-router';
import { useCurrentUser } from '../session/useCurrentUser';
import { VerificationBanner } from '../session/VerificationBanner';
import { AccountMenu } from './AccountMenu';
import { APP_NAME } from './appName';
import styles from './AppLayout.module.css';

export function AppLayout() {
  const { data: user } = useCurrentUser();
  return (
    <>
      <a className={styles.skip} href="#main">
        Skip to content
      </a>
      <header className={styles.header}>
        <NavLink className={styles.brand} to="/jobs">
          {APP_NAME}
        </NavLink>
        <nav aria-label="Main navigation" className={styles.navigation}>
          <NavLink to="/jobs">Jobs</NavLink>
          <NavLink to="/applications">Applications</NavLink>
          {user?.is_admin && (
            <>
              <NavLink to="/admin/companies">Companies</NavLink>
              <NavLink to="/admin/runs">Runs</NavLink>
            </>
          )}
        </nav>
        {user && <AccountMenu user={user} />}
      </header>
      <main id="main" tabIndex={-1} className={styles.main}>
        <VerificationBanner />
        <Outlet />
      </main>
    </>
  );
}
