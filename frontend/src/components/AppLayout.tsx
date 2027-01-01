import { NavLink, Outlet } from 'react-router';
import { ProfileDialog } from '../pages/profile/ProfileDialog';
import { useProfileDialog } from '../pages/profile/useProfileDialog';
import { useJobSummary } from '../pages/jobs/useJobs';
import { useCurrentUser } from '../session/useCurrentUser';
import { AccountMenu } from './AccountMenu';
import { APP_NAME } from './appName';
import styles from './AppLayout.module.css';

export function AppLayout() {
  const { data: user } = useCurrentUser();
  const { data: summary } = useJobSummary();
  const profileDialog = useProfileDialog();
  const applications = summary?.active_applications;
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
          <NavLink to="/applications">
            Applications{applications !== undefined && <b>{applications}</b>}
          </NavLink>
          {user?.is_admin && (
            <>
              <NavLink to="/admin/companies">Companies</NavLink>
              <NavLink to="/admin/runs">Runs</NavLink>
            </>
          )}
        </nav>
        <span className={styles.date}>
          {new Date().toLocaleDateString('en-US', { dateStyle: 'long' })}
        </span>
        {user && <AccountMenu user={user} />}
      </header>
      <main id="main" tabIndex={-1} className={styles.main}>
        <Outlet />
      </main>
      {user && profileDialog.isOn && <ProfileDialog user={user} />}
    </>
  );
}
