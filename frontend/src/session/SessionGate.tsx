import type { ReactNode } from 'react';
import type { User } from '../api/types';
import { FormError } from '../components/FormError';
import { Spinner } from '../components/Spinner';
import { useCurrentUser } from './useCurrentUser';

interface SessionGateProps {
  children: (user: User | null) => ReactNode;
}

export function SessionGate({ children }: SessionGateProps) {
  const { data: user, error } = useCurrentUser();
  if (user !== undefined) return children(user);
  if (error) return <FormError error={error} />;
  return <Spinner />;
}
