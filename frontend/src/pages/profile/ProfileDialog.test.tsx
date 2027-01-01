import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { focusManager } from '@tanstack/react-query';
import type { Preset, Profile } from '../../api/types';
import { AppRoutes } from '../../routes';
import {
  CONFIRMED_PROFILE,
  EMPTY_PROFILE,
  makeJob,
  makePage,
  makePreset,
  makeSummary,
  makeUser,
} from '../../test/builders';
import { countCalls, fakeApi, holdReply, readSentBody, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';

const CTI: Preset = makePreset({ target_titles: ['Threat Hunter'], company_count: 425 });
const NURSING: Preset = makePreset({ id: 9, name: 'Nursing', target_titles: ['Nurse'] });
const ON_CTI: Profile = {
  ...CONFIRMED_PROFILE,
  target_titles: CTI.target_titles,
  preset_id: CTI.id,
  version: 4,
};
const OWN: Profile = { ...CONFIRMED_PROFILE, target_titles: ['Nurse'] };
const SAVE_FIRST = 'Save and Find Jobs';
const SAVE_AGAIN = 'Save Changes';

async function openProfile(
  profile: Profile,
  replies: FakeReply[] = [],
  route = '/jobs?profile=open',
) {
  const fetch = fakeApi([
    ...replies,
    {
      path: '/api/auth/me',
      body: makeUser({ has_confirmed_profile: profile.confirmed_at !== null }),
    },
    { path: '/api/profile', body: profile },
    { path: '/api/presets', body: [CTI, NURSING] },
    { path: '/api/jobs/summary', body: makeSummary() },
    { path: '/api/jobs?min_score=20&sort=score&direction=desc&page=1', body: makePage([]) },
  ]);
  const app = renderApp(<AppRoutes />, { route });
  const popup = within(await screen.findByRole('dialog'));
  await popup.findByLabelText('Target job titles *');
  return { ...app, fetch, popup };
}

function listSaves(fetch: ReturnType<typeof fakeApi>): string[] {
  const saves: string[] = [];
  for (const [url, init] of fetch.mock.calls) if (init?.method === 'PUT') saves.push(String(url));
  return saves;
}

async function expectPopupClosed() {
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
}

test('a new user types one title, saves, and watches scoring start', async () => {
  const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [
    { path: '/api/profile', method: 'PUT', body: { ...OWN, version: 1 } },
  ]);
  expect(popup.getByRole('heading', { name: 'Set up your job profile' })).toBeVisible();
  await user.type(popup.getByLabelText('Target job titles *'), 'Staff Accountant');
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  await expectPopupClosed();
  expect(screen.getByRole('complementary', { name: 'Run Stats' })).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toMatchObject({
    target_titles: ['Staff Accountant'],
    max_posting_age_days: 90,
    summary: null,
  });
});

test('a new user can finish later and comes back through the empty table', async () => {
  const { user, popup } = await openProfile(EMPTY_PROFILE);
  await user.click(popup.getByRole('button', { name: 'Finish Later' }));
  await expectPopupClosed();
  await user.click(await screen.findByRole('button', { name: 'Finish Setup' }));
  expect(await screen.findByRole('dialog')).toBeVisible();
});

test('a new user can pick a preset and answer nothing', async () => {
  const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [
    { path: '/api/profile/preset', method: 'PUT', body: ON_CTI },
  ]);
  await user.click(popup.getByRole('radio', { name: /CTI.*425 companies/ }));
  expect(popup.getByText('Threat Hunter')).toBeVisible();
  expect(popup.getByLabelText('Target job titles *')).toBeDisabled();
  expect(popup.getByLabelText('Zip code')).toBeEnabled();
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  await expectPopupClosed();
  expect(readSentBody(fetch, 'PUT')).toEqual({ preset_id: CTI.id });
});

test('looking at a preset keeps what the user already typed', async () => {
  const { user, popup } = await openProfile(EMPTY_PROFILE);
  await user.type(popup.getByLabelText('Target job titles *'), 'Baker{Enter}');
  await user.click(popup.getByRole('radio', { name: /CTI/ }));
  expect(popup.queryByText('Baker')).not.toBeInTheDocument();
  await user.click(popup.getByRole('radio', { name: /My own answers/ }));
  expect(popup.getByText('Baker')).toBeVisible();
});

test('the zip code is saved before the preset, which may need it', async () => {
  const placed = { ...EMPTY_PROFILE, zip_code: '00011', radius_miles: 30 };
  const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [
    { path: '/api/profile/distance', method: 'PUT', body: placed },
    { path: '/api/profile/preset', method: 'PUT', body: { ...ON_CTI, zip_code: '00011' } },
  ]);
  await user.type(popup.getByLabelText('Zip code'), '00011');
  await user.click(popup.getByRole('radio', { name: /CTI/ }));
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  await expectPopupClosed();
  expect(listSaves(fetch)).toEqual(['/api/profile/distance', '/api/profile/preset']);
});

test('a refused zip code keeps the popup open and leaves the profile unsaved', async () => {
  const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [
    {
      path: '/api/profile/distance',
      method: 'PUT',
      status: 422,
      body: { detail: 'No US zip code 99999' },
    },
  ]);
  await user.type(popup.getByLabelText('Target job titles *'), 'Baker{Enter}');
  await user.type(popup.getByLabelText('Zip code'), '99999');
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  expect(await popup.findByRole('alert')).toHaveTextContent('No US zip code 99999');
  expect(listSaves(fetch)).toEqual(['/api/profile/distance']);
});

test('saving without a title or keyword explains what is missing', async () => {
  const { user, popup } = await openProfile(EMPTY_PROFILE);
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  expect(await popup.findByRole('alert')).toHaveTextContent(
    'Add at least one target title or title keyword.',
  );
});

test('a missing title is caught before the distance is saved', async () => {
  const { user, fetch, popup } = await openProfile(OWN);
  await user.click(popup.getByRole('button', { name: 'Remove Nurse' }));
  await user.type(popup.getByLabelText('Zip code'), '00011');
  await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
  expect(await popup.findByRole('alert')).toHaveTextContent('Add at least one target title');
  expect(listSaves(fetch)).toEqual([]);
});

test('the preset cannot be changed while a save is running', async () => {
  const { after, release } = holdReply();
  const { user, popup } = await openProfile(EMPTY_PROFILE, [
    { path: '/api/profile/preset', method: 'PUT', body: ON_CTI, after },
  ]);
  await user.click(popup.getByRole('radio', { name: /CTI/ }));
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  expect(popup.getByRole('radio', { name: /Nursing/ })).toBeDisabled();
  release();
  await expectPopupClosed();
});

test('the browser’s Back button closes the popup and stays on the page', async () => {
  const { user, popup, router } = await openProfile(OWN);
  await user.click(popup.getByRole('button', { name: 'Cancel' }));
  await user.click(await screen.findByRole('button', { name: 'Edit My Profile' }));
  await screen.findByRole('dialog');
  await act(() => router.navigate(-1));
  await expectPopupClosed();
  expect(router.state.location.pathname).toBe('/jobs');
});

test('a job in the same link waits until the popup closes', async () => {
  const { user, popup } = await openProfile(
    OWN,
    [{ path: '/api/jobs/7', body: makeJob() }],
    '/jobs?profile=open&job=7',
  );
  expect(screen.getAllByRole('dialog')).toHaveLength(1);
  await user.click(popup.getByRole('button', { name: 'Cancel' }));
  await user.click(await screen.findByRole('button', { name: 'Close' }));
  await expectPopupClosed();
  expect(screen.getByRole('button', { name: 'Edit My Profile' })).toBeVisible();
});

test('going back after a save does not open the popup again', async () => {
  const { user, popup, router } = await openProfile(OWN, [
    { path: '/api/profile/distance', method: 'PUT', body: { ...OWN, zip_code: '00011' } },
  ]);
  await user.type(popup.getByLabelText('Zip code'), '00011');
  await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
  await expectPopupClosed();
  await act(() => router.navigate(-1));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

test('a refused save shows the server reason', async () => {
  const { user, popup } = await openProfile(OWN, [
    {
      path: '/api/profile',
      method: 'PUT',
      status: 422,
      body: { detail: 'salary_currency must be a currency code' },
    },
  ]);
  await user.type(popup.getByLabelText('Target job titles *'), 'Baker{Enter}');
  await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
  expect(await popup.findByRole('alert')).toHaveTextContent('must be a currency code');
});

test('a profile that cannot be loaded says why', async () => {
  fakeApi([
    { path: '/api/auth/me', body: makeUser() },
    { path: '/api/profile', status: 500, body: { detail: 'Service unavailable' } },
    { path: '/api/presets', body: [] },
  ]);
  renderApp(<AppRoutes />, { route: '/account?profile=open' });
  const popup = within(await screen.findByRole('dialog'));
  expect(await popup.findByRole('alert')).toHaveTextContent('Service unavailable');
});

describe('resume', () => {
  const DRAFT = {
    ...EMPTY_PROFILE,
    target_titles: ['Nurse'],
    summary: 'Drafted summary.',
    skills: ['Triage'],
  };

  test('choosing a file fills empty fields, keeps typed ones and lists what it filled', async () => {
    const { user, popup } = await openProfile(EMPTY_PROFILE, [
      { path: '/api/profile/draft', method: 'POST', body: DRAFT },
      { path: '/api/profile/resume', method: 'DELETE', status: 204 },
    ]);
    await user.type(popup.getByLabelText('Summary'), 'My own summary.');
    await user.upload(popup.getByLabelText('Resume file'), new File(['x'], 'resume.pdf'));
    expect(
      await popup.findByText('Filled in: Target job titles, Skills. Check them, then save.'),
    ).toBeVisible();
    expect(popup.getByLabelText('Summary')).toHaveValue('My own summary.');
    await user.click(popup.getByRole('button', { name: 'Delete resume text' }));
    await waitFor(() =>
      expect(popup.queryByRole('button', { name: 'Delete resume text' })).not.toBeInTheDocument(),
    );
  });

  test('a dropped resume replaces a chosen preset with the user’s own answers', async () => {
    const { user, popup } = await openProfile(EMPTY_PROFILE, [
      { path: '/api/profile/draft', method: 'POST', body: DRAFT },
    ]);
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    fireEvent.drop(popup.getByText('Drop your resume here'), {
      dataTransfer: { files: [new File(['x'], 'resume.pdf')] },
    });
    expect(await popup.findByRole('button', { name: 'Remove Nurse' })).toBeEnabled();
    expect(popup.getByRole('radio', { name: /My own answers/ })).toBeChecked();
  });

  test('a resume that cannot be read is explained', async () => {
    const { user, popup } = await openProfile(EMPTY_PROFILE, [
      {
        path: '/api/profile/draft',
        method: 'POST',
        status: 422,
        body: { detail: 'No text found in that file' },
      },
    ]);
    await user.type(popup.getByLabelText('Resume text'), 'x');
    await user.click(popup.getByRole('button', { name: 'Fill In Form' }));
    expect(await popup.findByRole('alert')).toHaveTextContent('No text found in that file');
  });
});

test.each(['Cancel', 'Close', 'Back'])('%s asks before dropping unsaved changes', async (way) => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
  const { user, popup, router } = await openProfile(OWN);
  await user.type(popup.getByLabelText('Summary'), 'Not saved yet');
  async function leave() {
    if (way === 'Back') await act(() => router.navigate('/account'));
    else await user.click(popup.getByRole('button', { name: way }));
  }
  await leave();
  expect(popup.getByLabelText('Summary')).toHaveValue('Not saved yet');
  confirm.mockReturnValue(true);
  await leave();
  await expectPopupClosed();
  expect(confirm).toHaveBeenCalledTimes(2);
});

describe('a shared preset', () => {
  afterEach(() => focusManager.setFocused(undefined));

  test('can be edited, with a warning that it changes for everyone', async () => {
    const { user, fetch, popup } = await openProfile(ON_CTI, [
      { path: '/api/presets/4', method: 'PUT', body: { ...ON_CTI, version: 5 } },
    ]);
    expect(popup.getByText(/changes it for everyone/)).toBeVisible();
    await user.type(popup.getByLabelText('Skills'), 'OSINT');
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(readSentBody(fetch, 'PUT')).toMatchObject({
      target_titles: ['Threat Hunter'],
      skills: ['OSINT'],
      profile_version: 4,
    });
  });

  test('keeps unsaved changes when another user edits it, and the save is refused', async () => {
    const { user, queryClient, popup } = await openProfile(ON_CTI);
    await user.type(popup.getByLabelText('Summary'), 'My words');
    fakeApi([
      { path: '/api/auth/me', body: makeUser() },
      { path: '/api/profile', body: { ...ON_CTI, version: 5 } },
      { path: '/api/presets', body: [CTI] },
      {
        path: '/api/presets/4',
        method: 'PUT',
        status: 409,
        body: { detail: 'This preset changed after you opened it.' },
      },
    ]);
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    await waitFor(() =>
      expect(queryClient.getQueryData(['profile', 'user-1'])).toMatchObject({ version: 5 }),
    );
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    expect(await popup.findByText(/changed after you opened it/)).toBeVisible();
    expect(readSentBody(vi.mocked(window.fetch), 'PUT')).toMatchObject({ profile_version: 4 });
    expect(popup.getByLabelText('Summary')).toHaveValue('My words');
  });

  test('can be left, keeping its values as the user’s own', async () => {
    const { user, fetch, popup } = await openProfile(ON_CTI, [
      { path: '/api/profile', method: 'PUT', body: { ...ON_CTI, preset_id: null } },
    ]);
    await user.click(popup.getByRole('radio', { name: /My own answers/ }));
    expect(popup.queryByText(/changes it for everyone/)).not.toBeInTheDocument();
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(readSentBody(fetch, 'PUT')).toMatchObject({ target_titles: ['Threat Hunter'] });
  });

  test('asks before it replaces the user’s own profile', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, fetch, popup } = await openProfile(OWN, [
      { path: '/api/profile/preset', method: 'PUT', body: ON_CTI },
    ]);
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('Your answers will be lost'));
    expect(countCalls(fetch, '/api/profile/preset')).toBe(0);
    confirm.mockReturnValue(true);
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(countCalls(fetch, '/api/profile/preset')).toBe(1);
  });

  test('asks before a switch drops unsaved changes to it', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, fetch, popup } = await openProfile(ON_CTI);
    await user.type(popup.getByLabelText('Summary'), 'My words');
    await user.click(popup.getByRole('radio', { name: /Nursing/ }));
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('unsaved changes will be lost'));
    expect(listSaves(fetch)).toEqual([]);
  });

  test('can be swapped for another without a question when nothing was changed', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, popup } = await openProfile(ON_CTI, [
      { path: '/api/profile/preset', method: 'PUT', body: { ...ON_CTI, preset_id: NURSING.id } },
    ]);
    await user.click(popup.getByRole('radio', { name: /Nursing/ }));
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(confirm).not.toHaveBeenCalled();
  });
});
