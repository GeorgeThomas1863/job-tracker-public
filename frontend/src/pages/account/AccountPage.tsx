import { useCurrentUser } from '../../session/useCurrentUser';
import { LogoutButton } from '../../session/LogoutButton';
import ChangePasswordForm from './ChangePasswordForm';
import styles from './AccountPage.module.css';

export default function AccountPage() {
  const { data: user } = useCurrentUser();
  return (
    <section className={styles.page}>
      <h1>Account</h1>
      <dl>
        <dt>Email</dt>
        <dd>{user?.email}</dd>
        <dt>Username</dt>
        <dd>{user?.username}</dd>
      </dl>
      <h2>Change password</h2>
      <ChangePasswordForm />
      <hr />
      <LogoutButton />
    </section>
  );
}
