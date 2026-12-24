import { Link, Navigate } from 'react-router';
import { FormError } from '../components/FormError';
import { Spinner } from '../components/Spinner';
import { useEndSession } from './useLogout';

export function LogoutPage() {
  const { error, wasRequested } = useEndSession();
  // A link from outside the app must not be able to log the user out.
  if (!wasRequested) return <Navigate to="/" replace />;
  if (!error) return <Spinner label="Logging out…" />;
  return (
    <main>
      <FormError error={error} />
      <Link to="/">Back to jobs</Link>
    </main>
  );
}
