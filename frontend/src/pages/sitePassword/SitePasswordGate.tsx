import type { ReactNode } from 'react';
import { FormError } from '../../components/FormError';
import { Spinner } from '../../components/Spinner';
import SitePasswordPage from './SitePasswordPage';
import { useSiteAccess } from './useSiteAccess';

export function SitePasswordGate({ children }: { children: ReactNode }) {
  const { data: access, error } = useSiteAccess();
  if (access) return access.has_access ? children : <SitePasswordPage />;
  if (error) return <FormError error={error} />;
  return <Spinner />;
}
