import { useMutation } from '@tanstack/react-query';
import { request } from '../api/client';

export const VERIFICATION_SENT = 'Verification email sent.';

export function useResendVerification() {
  return useMutation({
    mutationFn: () => request<void>('/auth/resend-verification', { method: 'POST' }),
  });
}
