import { Button } from '../components/Button';
import { useLogout } from './useLogout';

export function LogoutButton() {
  const logout = useLogout();
  return (
    <Button variant="secondary" onClick={logout}>
      Log out
    </Button>
  );
}
