import { Link } from 'react-router';
import type { User } from '../api/types';
import { LogoutButton } from '../session/LogoutButton';
import styles from './AccountMenu.module.css';

interface AccountMenuProps {
  user: User;
}

export function AccountMenu({ user }: AccountMenuProps) {
  return (
    <details className={styles.menu}>
      <summary>{user.username}</summary>
      <div className={styles.items}>
        <Link to="/profile">Profile</Link>
        <Link to="/account">Account</Link>
        <LogoutButton />
      </div>
    </details>
  );
}
