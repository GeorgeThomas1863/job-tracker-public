import type { User } from '../api/types';
import { PROFILE_URL } from '../pages/profile/useProfileDialog';

const JOBS_PATH = '/jobs';

// A new user lands on the dashboard with the profile popup open.
export function homePath(user: User): string {
  return user.has_confirmed_profile ? JOBS_PATH : PROFILE_URL;
}
