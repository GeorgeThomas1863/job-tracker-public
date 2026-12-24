import { useMutation } from '@tanstack/react-query';
import { request } from '../../api/client';
import type { ChangePasswordRequest } from '../../api/types';

export function useChangePassword() {
  return useMutation({
    mutationFn: (body: ChangePasswordRequest) =>
      request<void>('/auth/change-password', { method: 'POST', body }),
  });
}
