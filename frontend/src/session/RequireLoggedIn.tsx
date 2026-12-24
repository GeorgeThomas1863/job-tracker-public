import { Navigate, Outlet } from 'react-router';
import { SessionGate } from './SessionGate';

export function RequireLoggedIn() {
  // Keyed by user, so another account never inherits what is typed on the screen.
  return (
    <SessionGate>
      {(user) => (user ? <Outlet key={user.id} /> : <Navigate to="/login" replace />)}
    </SessionGate>
  );
}
