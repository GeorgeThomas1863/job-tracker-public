import { Outlet } from 'react-router';
import { SessionGate } from './SessionGate';

export function RequireAdmin() {
  return (
    <SessionGate>{(user) => (user?.is_admin ? <Outlet /> : <h1>Access denied</h1>)}</SessionGate>
  );
}
