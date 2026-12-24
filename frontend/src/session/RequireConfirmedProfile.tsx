import { Navigate, Outlet } from 'react-router';
import { SessionGate } from './SessionGate';

export function RequireConfirmedProfile() {
  return (
    <SessionGate>
      {(user) => (user?.has_confirmed_profile ? <Outlet /> : <Navigate to="/profile" replace />)}
    </SessionGate>
  );
}
