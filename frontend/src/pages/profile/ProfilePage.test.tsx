import { act, screen } from '@testing-library/react';
import { Link, Route, Routes } from 'react-router';
import type { Profile } from '../../api/types';
import { EMPTY_PROFILE, makeUser } from '../../test/builders';
import { fakeApi, readSentBody, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import ProfilePage from './ProfilePage';

const USER = makeUser({ has_confirmed_profile: false });
const CONFIRMED: Profile = {
  ...EMPTY_PROFILE,
  target_titles: ['Electrician'],
  confirmed_at: '2026-12-20T10:00:00Z',
};

interface Setup {
  profile?: Profile;
  isVerified?: boolean;
  replies?: FakeReply[];
}

const RESUME_LINE = 'Fill in from a resume (optional)';

async function openProfile({
  profile = EMPTY_PROFILE,
  isVerified = true,
  replies = [],
}: Setup = {}) {
  const fetch = fakeApi([
    { path: '/api/auth/me', body: { ...USER, is_verified: isVerified } },
    { path: '/api/profile', body: profile },
    ...replies,
  ]);
  const app = renderApp(
    <>
      <Link to="/jobs">Jobs</Link>
      <Link to="/profile">Profile</Link>
      <Routes>
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/jobs" element={<h1>Job list</h1>} />
      </Routes>
    </>,
    { route: '/profile' },
  );
  await screen.findByRole('group', { name: 'Jobs you want' });
  return { ...app, fetch };
}

async function openResume(user: ReturnType<typeof renderApp>['user']) {
  await user.click(screen.getByText(RESUME_LINE));
}

test('a form with only a title is saved and confirmed', async () => {
  const saved = { ...CONFIRMED, target_titles: ['Staff Accountant'] };
  const { user, fetch } = await openProfile({
    replies: [{ path: '/api/profile', method: 'PUT', body: saved }],
  });
  await user.type(screen.getByLabelText('Target titles'), 'Staff Accountant');
  await user.click(screen.getByRole('button', { name: 'Confirm profile' }));
  expect(await screen.findByText(/Profile saved/)).toBeVisible();
  expect(screen.getByRole('button', { name: 'Save changes' })).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toMatchObject({
    target_titles: ['Staff Accountant'],
    max_posting_age_days: 90,
    summary: null,
  });
});

test('saving without a title or keyword explains what is missing', async () => {
  const { user } = await openProfile();
  await user.click(screen.getByRole('button', { name: 'Confirm profile' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Add at least one target title or title keyword.',
  );
});

test('a refused save shows the server reason', async () => {
  const refusal = {
    path: '/api/profile',
    method: 'PUT',
    status: 422,
    body: { detail: 'countries contains an unknown country code' },
  };
  const { user } = await openProfile({ profile: CONFIRMED, replies: [refusal] });
  await user.click(screen.getByRole('button', { name: 'Save changes' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('unknown country code');
});

test('a profile that cannot be loaded says why', async () => {
  fakeApi([
    { path: '/api/auth/me', body: USER },
    { path: '/api/profile', status: 500, body: { detail: 'Service unavailable' } },
  ]);
  renderApp(<ProfilePage />);
  expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
});

test('an unverified user can save but is told to verify before using a resume', async () => {
  const { user } = await openProfile({
    isVerified: false,
    replies: [{ path: '/api/profile', method: 'PUT', body: CONFIRMED }],
  });
  await openResume(user);
  expect(screen.getByText(/Verify your email first/)).toBeVisible();
  expect(screen.getByLabelText('Or paste resume text')).toBeDisabled();
  await user.type(screen.getByLabelText('Target titles'), 'Electrician');
  await user.click(screen.getByRole('button', { name: 'Confirm profile' }));
  expect(await screen.findByText(/Matching starts after you verify your email/)).toBeVisible();
});

test('a resume draft fills empty fields, keeps typed ones and lists what it filled', async () => {
  const draft = {
    ...EMPTY_PROFILE,
    target_titles: ['Nurse'],
    summary: 'Drafted summary.',
    countries: ['CA'],
  };
  const { user } = await openProfile({
    replies: [
      { path: '/api/profile/draft', method: 'POST', body: draft },
      { path: '/api/profile/resume', method: 'DELETE', status: 204 },
    ],
  });
  await openResume(user);
  await user.type(screen.getByLabelText('Summary'), 'My own summary.');
  await user.type(screen.getByLabelText('Or paste resume text'), 'Resume of a nurse');
  await user.click(screen.getByRole('button', { name: 'Fill in empty fields' }));
  expect(
    await screen.findByText('Filled in: Target titles, Countries. Check them, then save.'),
  ).toBeVisible();
  expect(screen.getByLabelText('Summary')).toHaveValue('My own summary.');
  expect(screen.getByRole('button', { name: 'Remove Canada' })).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Delete resume text' }));
  expect(screen.queryByRole('button', { name: 'Delete resume text' })).not.toBeInTheDocument();
});

test('a resume that cannot be read is explained', async () => {
  const failure = {
    path: '/api/profile/draft',
    method: 'POST',
    status: 422,
    body: { detail: 'No text found in that file' },
  };
  const { user } = await openProfile({ replies: [failure] });
  await openResume(user);
  await user.type(screen.getByLabelText('Or paste resume text'), 'x');
  await user.click(screen.getByRole('button', { name: 'Fill in empty fields' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No text found in that file');
});

test('countries are found by name and stored as codes', async () => {
  const { user, fetch } = await openProfile({
    profile: CONFIRMED,
    replies: [{ path: '/api/profile', method: 'PUT', body: CONFIRMED }],
  });
  await user.type(screen.getByLabelText('Countries'), 'germ');
  await user.click(screen.getByRole('button', { name: 'Germany' }));
  await user.click(screen.getByRole('button', { name: 'Save changes' }));
  await screen.findByText(/Profile saved/);
  expect(readSentBody(fetch, 'PUT')).toMatchObject({ countries: ['DE'] });
});

test('leaving with unsaved changes asks first', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
  const { user } = await openProfile();
  await user.type(screen.getByLabelText('Summary'), 'Not saved yet');
  await user.click(screen.getByRole('link', { name: 'Jobs' }));
  expect(screen.getByLabelText('Summary')).toHaveValue('Not saved yet');
  confirm.mockReturnValue(true);
  await user.click(screen.getByRole('link', { name: 'Jobs' }));
  expect(await screen.findByRole('heading', { name: 'Job list' })).toBeVisible();
  expect(confirm).toHaveBeenCalledTimes(2);
});

test('the browser Back button asks before dropping unsaved changes', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
  const { user, router } = await openProfile();
  await user.click(screen.getByRole('link', { name: 'Jobs' }));
  await user.click(screen.getByRole('link', { name: 'Profile' }));
  await user.type(await screen.findByLabelText('Summary'), 'Not saved yet');
  await act(() => router.navigate(-1));
  expect(screen.getByLabelText('Summary')).toHaveValue('Not saved yet');
  confirm.mockReturnValue(true);
  await act(() => router.navigate(-1));
  expect(await screen.findByRole('heading', { name: 'Job list' })).toBeVisible();
  expect(confirm).toHaveBeenCalledTimes(2);
});

test('a confirmed profile can be re-scored', async () => {
  const { user } = await openProfile({
    profile: CONFIRMED,
    replies: [{ path: '/api/profile/rescore', method: 'POST', status: 202, body: { queued: 7 } }],
  });
  await user.click(screen.getByRole('button', { name: 'Re-score my jobs' }));
  expect(await screen.findByText('Jobs queued for re-scoring: 7')).toBeVisible();
});
