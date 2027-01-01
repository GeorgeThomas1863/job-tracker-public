import { LogoutButton } from '../../session/LogoutButton';
import { useCurrentUser } from '../../session/useCurrentUser';
import ChangePasswordForm from './ChangePasswordForm';
import JobProfileSection from './JobProfileSection';
import styles from './AccountPage.module.css';

export default function AccountPage() {
  const { data: user } = useCurrentUser();
  return (
    <div className={styles.page}>
      <h1>Account Settings</h1>
      {user && <JobProfileSection userId={user.id} />}
      <section>
        <h2>Login</h2>
        <dl>
          <dt>Username</dt>
          <dd>{user?.username}</dd>
          <dt>Email</dt>
          <dd>{user?.email}</dd>
        </dl>
        <LogoutButton />
      </section>
      <section>
        <h2>Change password</h2>
        <ChangePasswordForm />
      </section>
    </div>
  );
}
