import { screen } from '@testing-library/react';
import { EMPTY_PROFILE, makePreset, makeUser } from '../../test/builders';
import type { Profile } from '../../api/types';
import { fakeApi, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import AccountPage from './AccountPage';

const USER = makeUser();
const PROFILE: Profile = {
  ...EMPTY_PROFILE,
  target_titles: ['Threat Hunter', 'Analyst'],
  seniority_levels: ['senior'],
  zip_code: '00011',
  radius_miles: 25,
  preset_id: 4,
  confirmed_at: '2026-12-20T10:00:00Z',
};

function renderAccount(reply: FakeReply) {
  fakeApi([
    { path: '/api/auth/me', body: USER },
    { path: '/api/profile', body: PROFILE },
    { path: '/api/presets', body: [makePreset()] },
    reply,
  ]);
  return renderApp(<AccountPage />, { route: '/account' });
}

async function changePassword(reply: FakeReply) {
  const { user } = renderAccount(reply);
  expect(await screen.findByText('user@example.test')).toBeVisible();
  await user.type(screen.getByLabelText('Current password'), 'old long password');
  await user.type(screen.getByLabelText('New password'), 'new long password');
  await user.click(screen.getByRole('button', { name: 'Change password' }));
}

test('changing the password confirms it and clears the form', async () => {
  await changePassword({ path: '/api/auth/change-password', method: 'POST', status: 204 });
  expect(await screen.findByText('Password changed. Other sessions have ended.')).toBeVisible();
  expect(screen.getByLabelText('Current password')).toHaveValue('');
});

test('a wrong current password is explained', async () => {
  await changePassword({
    path: '/api/auth/change-password',
    method: 'POST',
    status: 422,
    body: { detail: 'Current password is wrong' },
  });
  expect(await screen.findByRole('alert')).toHaveTextContent('Current password is wrong');
});

test('the job profile is summed up and can be edited from here', async () => {
  const { user, router } = renderAccount({ path: '/unused' });
  expect(await screen.findByText('Threat Hunter, Analyst')).toBeVisible();
  expect(await screen.findByText('CTI')).toBeVisible();
  expect(screen.getByText('Within 25 miles of 00011, remote jobs included')).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Edit Job Profile' }));
  expect(router.state.location.search).toBe('?profile=open');
});
