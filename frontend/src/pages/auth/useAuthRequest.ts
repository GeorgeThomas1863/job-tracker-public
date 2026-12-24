import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { request } from '../../api/client';
import type { LoginRequest, SignupRequest, User } from '../../api/types';
import { homePath } from '../../session/homePath';
import { CURRENT_USER_QUERY_KEY } from '../../session/useCurrentUser';

export function useAuthenticate<Body extends LoginRequest | SignupRequest>(
  path: '/auth/login' | '/auth/signup',
) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useMutation({
    mutationFn: (body: Body) => request<User>(path, { method: 'POST', body }),
    onSuccess(user) {
      queryClient.setQueryData(CURRENT_USER_QUERY_KEY, user);
      navigate(homePath(user), { replace: true });
    },
  });
}

export function useAuthRequest<Body>(path: string) {
  return useMutation({ mutationFn: (body: Body) => request<void>(path, { method: 'POST', body }) });
}
