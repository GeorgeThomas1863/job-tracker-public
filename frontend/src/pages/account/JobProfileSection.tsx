import { SENIORITY_LABELS } from '../../api/labels';
import type { Profile, SeniorityLevel } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { usePresets, useProfile } from '../profile/useProfile';
import { useProfileDialog } from '../profile/useProfileDialog';
import styles from './AccountPage.module.css';

const EMPTY = '—';

export default function JobProfileSection({ userId }: { userId: string }) {
  const { turnOn: openProfile } = useProfileDialog();
  const { data: profile, error } = useProfile(userId);
  const { data: presets } = usePresets();
  const preset = presets?.find((candidate) => candidate.id === profile?.preset_id);
  return (
    <section>
      <header className={styles.heading}>
        <h2>Job profile</h2>
        <Button onClick={openProfile}>Edit Job Profile</Button>
      </header>
      <FormError error={error} />
      {profile && !profile.confirmed_at && <p>Not set up yet.</p>}
      {profile?.confirmed_at && (
        <dl>
          <dt>Started from</dt>
          <dd>{preset?.name ?? 'None'}</dd>
          <dt>Target job titles</dt>
          <dd>{profile.target_titles.join(', ') || EMPTY}</dd>
          <dt>Words in the title</dt>
          <dd>{profile.title_keywords.join(', ') || EMPTY}</dd>
          <dt>Seniority</dt>
          <dd>{listSeniority(profile.seniority_levels)}</dd>
          <dt>Location</dt>
          <dd>{describePlace(profile)}</dd>
          <dt>Resume</dt>
          <dd>{profile.has_resume ? 'Saved' : 'None'}</dd>
        </dl>
      )}
    </section>
  );
}

function listSeniority(levels: readonly SeniorityLevel[]): string {
  const labels: string[] = [];
  for (const level of levels) labels.push(SENIORITY_LABELS[level]);
  return labels.join(', ') || 'Any';
}

function describePlace(profile: Profile): string {
  if (profile.remote_only) return 'Remote jobs only';
  if (!profile.zip_code) return 'Anywhere';
  const remote = profile.include_remote ? ', remote jobs included' : '';
  return `Within ${profile.radius_miles} miles of ${profile.zip_code}${remote}`;
}
