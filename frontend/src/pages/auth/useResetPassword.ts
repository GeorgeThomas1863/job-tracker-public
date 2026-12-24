import { useMutation, useQueryClient } from '@tanstack/react-query';
import { request } from '../../api/client';
import type { ResetPasswordRequest } from '../../api/types';
import { CURRENT_USER_QUERY_KEY } from '../../session/useCurrentUser';

export function useResetPassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: ResetPasswordRequest) =>
      request<void>('/auth/reset-password', { method: 'POST', body }),
    // A reset ends every session, including one open in this browser.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CURRENT_USER_QUERY_KEY }),
  });
}
