import { FormError } from '../../components/FormError';
import { Spinner } from '../../components/Spinner';
import { useCurrentUser } from '../../session/useCurrentUser';
import ProfileForm from './ProfileForm';
import { useProfile } from './useProfile';
import styles from './ProfilePage.module.css';

export default function ProfilePage() {
  const { data: user } = useCurrentUser();
  const { data: profile, error } = useProfile(user?.id);
  return (
    <div className={styles.column}>
      <h1>Profile</h1>
      {user && profile ? (
        <ProfileForm key={user.id} user={user} profile={profile} />
      ) : (
        <>
          <FormError error={error} />
          {!error && <Spinner label="Loading your profile…" />}
        </>
      )}
    </div>
  );
}
