import { Navigate, Outlet } from 'react-router';
import { homePath } from './homePath';
import { SessionGate } from './SessionGate';

export function RequireLoggedOut() {
  return (
    <SessionGate>
      {(user) => (user ? <Navigate to={homePath(user)} replace /> : <Outlet />)}
    </SessionGate>
  );
}
