import type { User } from '../api/types';

export function homePath(user: User): '/jobs' | '/profile' {
  return user.has_confirmed_profile ? '/jobs' : '/profile';
}
