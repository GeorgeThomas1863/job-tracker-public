import { act, screen, waitFor } from '@testing-library/react';
import { focusManager } from '@tanstack/react-query';
import { Route, Routes } from 'react-router';
import type { Preset, Profile } from '../../api/types';
import { EMPTY_PROFILE, makeUser } from '../../test/builders';
import { fakeApi, readSentBody, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import ProfilePage from './ProfilePage';
import { readProfileValues, toProfileFields } from './profileValues';

const CTI: Preset = {
  ...toProfileFields(readProfileValues(EMPTY_PROFILE)),
  id: 1,
  name: 'CTI',
  company_count: 0,
  target_titles: ['Threat Hunter'],
};
const CONFIRMED_AT = '2026-12-20T10:00:00Z';
const ON_CTI: Profile = {
  ...EMPTY_PROFILE,
  target_titles: CTI.target_titles,
  preset_id: CTI.id,
  version: 4,
  confirmed_at: CONFIRMED_AT,
};
const OWN: Profile = {
  ...EMPTY_PROFILE,
  target_titles: ['Nurse'],
  confirmed_at: CONFIRMED_AT,
};

function openProfile(profile: Profile, replies: FakeReply[] = []) {
  const profileReply = { path: '/api/profile', body: profile };
  const fetch = fakeApi([
    { path: '/api/auth/me', body: makeUser() },
    profileReply,
    { path: '/api/presets', body: [CTI] },
    ...replies,
  ]);
  const reply = fetch.getMockImplementation()!;
  fetch.mockImplementation(async (input, init) => {
    const response = await reply(input, init);
    const path = String(input);
    if (
      init?.method === 'PUT' &&
      response.ok &&
      (path === '/api/profile' ||
        path === '/api/profile/preset' ||
        path === '/api/profile/distance')
    ) {
      profileReply.body = (await response.clone().json()) as Profile;
    }
    return response;
  });
  const app = renderApp(
    <Routes>
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/jobs" element={<h1>Job list</h1>} />
    </Routes>,
    { route: '/profile' },
  );
  return { ...app, fetch };
}

test('a new user who picks a preset goes straight to the jobs', async () => {
  const { user, fetch } = openProfile(EMPTY_PROFILE, [
    { path: '/api/profile/preset', method: 'PUT', body: ON_CTI },
  ]);
  await user.click(await screen.findByRole('button', { name: 'Use the CTI preset' }));
  expect(await screen.findByRole('heading', { name: 'Job list' })).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toEqual({ preset_id: 1 });
});

test('a new user can create a profile instead', async () => {
  const { user } = openProfile(EMPTY_PROFILE);
  await user.click(await screen.findByRole('button', { name: 'Create my own profile' }));
  expect(screen.getByRole('button', { name: 'Confirm profile' })).toBeVisible();
});

test('a preset that cannot be chosen says why', async () => {
  const { user } = openProfile(EMPTY_PROFILE, [
    {
      path: '/api/profile/preset',
      method: 'PUT',
      status: 404,
      body: { detail: 'Preset not found' },
    },
  ]);
  await user.click(await screen.findByRole('button', { name: 'Use the CTI preset' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Preset not found');
});

test('saving a preset edits the shared one and warns that it changes for everyone', async () => {
  const { user, fetch } = openProfile(ON_CTI, [
    { path: '/api/presets/1', method: 'PUT', body: { ...ON_CTI, version: 5 } },
  ]);
  expect(await screen.findByText(/changes it for everyone/)).toBeVisible();
  expect(screen.queryByText('Fill in from a resume (optional)')).not.toBeInTheDocument();
  await user.type(screen.getByLabelText('Skills'), 'OSINT');
  await user.click(screen.getByRole('button', { name: 'Save changes' }));
  expect(await screen.findByText(/Profile saved/)).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toMatchObject({
    target_titles: ['Threat Hunter'],
    skills: ['OSINT'],
    profile_version: 4,
  });
});

describe('when another user edits the preset while it is open', () => {
  afterEach(() => focusManager.setFocused(undefined));

  function editElsewhere() {
    fakeApi([
      { path: '/api/auth/me', body: makeUser() },
      { path: '/api/profile', body: { ...ON_CTI, target_titles: ['Malware Analyst'], version: 5 } },
      { path: '/api/presets', body: [CTI] },
      {
        path: '/api/presets/1',
        method: 'PUT',
        status: 409,
        body: { detail: 'This preset changed after you opened it.' },
      },
    ]);
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
  }

  test('a form without unsaved changes shows the edit', async () => {
    openProfile(ON_CTI);
    await screen.findByRole('button', { name: 'Remove Threat Hunter' });
    editElsewhere();
    expect(await screen.findByRole('button', { name: 'Remove Malware Analyst' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Remove Threat Hunter' })).not.toBeInTheDocument();
  });

  test('unsaved changes stay and their save is rejected', async () => {
    const { user, queryClient } = openProfile(ON_CTI);
    await user.type(await screen.findByLabelText('Summary'), 'My words');
    editElsewhere();
    await waitFor(() =>
      expect(queryClient.getQueryData(['profile', 'user-1'])).toMatchObject({ version: 5 }),
    );
    await user.click(screen.getByRole('button', { name: 'Save changes' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('changed after you opened it');
    expect(readSentBody(vi.mocked(window.fetch), 'PUT')).toMatchObject({ profile_version: 4 });
    expect(screen.getByLabelText('Summary')).toHaveValue('My words');
  });
});

test('switching waits until a save has finished', async () => {
  const { user, fetch } = openProfile(OWN);
  await user.selectOptions(await screen.findByLabelText('Profile in use'), 'CTI');
  expect(screen.getByRole('button', { name: 'Switch' })).toBeEnabled();
  fetch.mockImplementation(() => new Promise<Response>(() => {}));
  await user.click(screen.getByRole('button', { name: 'Save changes' }));
  expect(screen.getByRole('button', { name: 'Switch' })).toBeDisabled();
});

test('replacing an own profile with a preset asks first', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
  const { user } = openProfile(OWN, [{ path: '/api/profile/preset', method: 'PUT', body: ON_CTI }]);
  await user.selectOptions(await screen.findByLabelText('Profile in use'), 'CTI');
  await user.click(screen.getByRole('button', { name: 'Switch' }));
  expect(confirm).toHaveBeenCalledWith(expect.stringContaining('Your answers will be lost'));
  expect(screen.getByRole('button', { name: 'Remove Nurse' })).toBeVisible();

  confirm.mockReturnValue(true);
  await user.click(screen.getByRole('button', { name: 'Switch' }));
  expect(await screen.findByRole('button', { name: 'Remove Threat Hunter' })).toBeVisible();
  expect(screen.getByText(/changes it for everyone/)).toBeVisible();
});

test('leaving a preset keeps its values as an own profile', async () => {
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  const { user, fetch } = openProfile(ON_CTI, [
    { path: '/api/profile', method: 'PUT', body: { ...ON_CTI, preset_id: null } },
  ]);
  await user.selectOptions(await screen.findByLabelText('Profile in use'), 'My own');
  await user.click(screen.getByRole('button', { name: 'Switch' }));
  expect(await screen.findByText('Fill in from a resume (optional)')).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toMatchObject({ target_titles: ['Threat Hunter'] });
});

test.each([OWN, ON_CTI])(
  'distance saves preserve unsaved profile or preset edits',
  async (profile) => {
    const saved = { ...profile, zip_code: '00011', radius_miles: 30, include_remote: true };
    const { user, queryClient } = openProfile(profile, [
      { path: '/api/profile/distance', method: 'PUT', body: saved },
    ]);
    await user.type(await screen.findByLabelText('Skills'), 'Unsaved skill');
    await user.type(screen.getByLabelText('Zip code'), '00011');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('Distance saved.')).toBeVisible();
    expect(screen.getByText('Unsaved skill')).toBeVisible();
    expect(queryClient.getQueryData(['profile', 'user-1'])).toEqual(saved);
  },
);

test('the distance control precedes the preset choices for a new user', async () => {
  openProfile({ ...EMPTY_PROFILE, remote_only: true });
  const choice = await screen.findByRole('button', { name: 'Use the CTI preset' });
  const distance = screen.getByRole('form', { name: 'Distance' });
  expect(distance.compareDocumentPosition(choice) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getByText(/The distance filter does nothing/)).toBeVisible();
  expect(screen.getByRole('link', { name: 'Zip codes from GeoNames' })).toHaveAttribute(
    'href',
    'https://www.geonames.org',
  );
});

test('a pending profile change disables distance saving', async () => {
  const { user, queryClient } = openProfile(OWN);
  await screen.findByLabelText('Skills');
  let finish!: () => void;
  const pending = new Promise<void>((resolve) => {
    finish = resolve;
  });
  const mutation = queryClient.getMutationCache().build(queryClient, {
    mutationKey: ['change-profile'],
    mutationFn: () => pending,
  });
  let result!: Promise<void>;
  await act(async () => {
    result = mutation.execute(undefined);
  });
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled());
  await user.click(screen.getByRole('button', { name: 'Save' }));
  await act(async () => {
    finish();
    await result;
  });
  await waitFor(() => expect(screen.getByRole('button', { name: 'Save' })).toBeEnabled());
});

test('switching presets replaces an unsaved distance draft with the copied values', async () => {
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  const { user } = openProfile(OWN, [
    {
      path: '/api/profile/preset',
      method: 'PUT',
      body: { ...ON_CTI, zip_code: '00013', radius_miles: 50, include_remote: false },
    },
  ]);
  await user.type(await screen.findByLabelText('Zip code'), '00011');
  await user.selectOptions(screen.getByLabelText('Profile in use'), 'CTI');
  await user.click(screen.getByRole('button', { name: 'Switch' }));
  await waitFor(() => expect(screen.getByLabelText('Zip code')).toHaveValue('00013'));
  expect(screen.getByLabelText('Miles')).toHaveValue(50);
  expect(screen.getByLabelText('Include remote jobs')).not.toBeChecked();
});

test('a new user cannot choose a preset during a distance save', async () => {
  const { user, fetch } = openProfile(EMPTY_PROFILE);
  const preset = await screen.findByRole('button', { name: 'Use the CTI preset' });
  fetch.mockImplementation(() => new Promise<Response>(() => {}));
  await user.type(screen.getByLabelText('Zip code'), '00011');
  await user.click(screen.getByRole('button', { name: 'Save' }));
  await waitFor(() => expect(preset).toBeDisabled());
  expect(screen.getByRole('button', { name: 'Create my own profile' })).toBeDisabled();
  await user.click(preset);
  expect(readSentBody(fetch, 'PUT')).toMatchObject({ zip_code: '00011' });
  for (const [url] of fetch.mock.calls) {
    expect(url).not.toBe('/api/profile/preset');
  }
});
