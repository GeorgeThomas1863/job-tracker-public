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
import { fakeApi, holdReply, readSentBody, type FakeReply } from '../../test/fakeApi';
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
    { path: '/api/profile', method: 'PUT', body: ON_CTI },
  ]);
  await user.click(popup.getByRole('radio', { name: /CTI.*425 companies/ }));
  expect(popup.getByText('Threat Hunter')).toBeVisible();
  expect(popup.getByText(/These are the CTI preset’s answers/)).toBeVisible();
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  await expectPopupClosed();
  expect(screen.getByRole('complementary', { name: 'Run Stats' })).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toMatchObject({
    target_titles: ['Threat Hunter'],
    preset_id: CTI.id,
  });
});

test('My settings brings back what the user typed before looking at presets', async () => {
  const { user, popup } = await openProfile(EMPTY_PROFILE);
  await user.type(popup.getByLabelText('Target job titles *'), 'Baker{Enter}');
  await user.click(popup.getByRole('radio', { name: /CTI/ }));
  expect(popup.queryByText('Baker')).not.toBeInTheDocument();
  await user.click(popup.getByRole('radio', { name: /Nursing/ }));
  await user.click(popup.getByRole('radio', { name: /My settings/ }));
  expect(popup.getByText('Baker')).toBeVisible();
});

test('the zip code is saved before the preset, which may need it', async () => {
  const placed = { ...EMPTY_PROFILE, zip_code: '00011', radius_miles: 30 };
  const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [
    { path: '/api/profile/distance', method: 'PUT', body: placed },
    { path: '/api/profile', method: 'PUT', body: { ...ON_CTI, zip_code: '00011' } },
  ]);
  await user.type(popup.getByLabelText('Zip code'), '00011');
  await user.click(popup.getByRole('radio', { name: /CTI/ }));
  await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
  await expectPopupClosed();
  expect(listSaves(fetch)).toEqual(['/api/profile/distance', '/api/profile']);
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
    { path: '/api/profile', method: 'PUT', body: ON_CTI, after },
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

  test('a resume dropped on a chosen preset fills its blanks and keeps its company list', async () => {
    const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [
      { path: '/api/profile/draft', method: 'POST', body: { ...DRAFT, remote_only: true } },
      { path: '/api/profile', method: 'PUT', body: ON_CTI },
    ]);
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    fireEvent.drop(popup.getByText('Drop your resume here'), {
      dataTransfer: { files: [new File(['x'], 'resume.pdf')] },
    });
    expect(await popup.findByText(/Filled in: Summary, Skills/)).toBeVisible();
    expect(popup.getByRole('radio', { name: /My settings/ })).toBeChecked();
    await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
    await expectPopupClosed();
    expect(readSentBody(fetch, 'PUT')).toMatchObject({
      target_titles: ['Threat Hunter'],
      skills: ['Triage'],
      remote_only: false,
      preset_id: CTI.id,
    });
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

describe('a preset as a starting point', () => {
  const SAVE_OK: FakeReply = {
    path: '/api/profile',
    method: 'PUT',
    body: { ...ON_CTI, version: 5 },
  };
  const CUSTOMIZED: Profile = { ...ON_CTI, skills: ['OSINT'] };
  const ONLY_CTI_COMPANIES = 'Search only the CTI preset’s 425 companies';
  const UNDO = 'Undo This Preset';

  afterEach(() => focusManager.setFocused(undefined));

  test('can be changed right after it is picked, and is saved as the user’s own', async () => {
    const { user, fetch, popup } = await openProfile(EMPTY_PROFILE, [SAVE_OK]);
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    expect(popup.getByRole('radio', { name: /CTI/ })).toBeChecked();
    await user.type(popup.getByLabelText('Skills'), 'OSINT{Enter}');
    expect(popup.getByRole('radio', { name: /My settings/ })).toBeChecked();
    expect(popup.getByText(/Started from the CTI preset.*affect only you/)).toBeVisible();
    await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
    await expectPopupClosed();
    expect(listSaves(fetch)).toEqual(['/api/profile']);
    expect(readSentBody(fetch, 'PUT')).toMatchObject({
      target_titles: ['Threat Hunter'],
      skills: ['OSINT'],
      preset_id: CTI.id,
    });
  });

  test('offers My settings only once an answer was changed', async () => {
    const { user, popup } = await openProfile(ON_CTI);
    const own = popup.getByRole('radio', { name: /My settings/ });
    expect(own).toBeDisabled();
    await user.type(popup.getByLabelText('Skills'), 'OSINT{Enter}');
    expect(own).toBeEnabled();
    expect(own).toBeChecked();
  });

  test('keeps its mark when only the distance changes', async () => {
    const { user, popup } = await openProfile(ON_CTI);
    await user.type(popup.getByLabelText('Zip code'), '00011');
    expect(popup.getByRole('radio', { name: /CTI/ })).toBeChecked();
  });

  test('picked again puts its answers back, and My settings undoes that', async () => {
    const { user, popup } = await openProfile(CUSTOMIZED);
    expect(popup.getByRole('radio', { name: /My settings/ })).toBeChecked();
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    expect(popup.queryByText('OSINT')).not.toBeInTheDocument();
    await user.click(popup.getByRole('radio', { name: /Nursing/ }));
    await user.click(popup.getByRole('radio', { name: /My settings/ }));
    expect(popup.getByText('OSINT')).toBeInTheDocument();
    expect(popup.getByText(/Started from the CTI preset/)).toBeVisible();
  });

  test('can be undone after its answers were changed', async () => {
    const { user, popup } = await openProfile(EMPTY_PROFILE);
    await user.type(popup.getByLabelText('Target job titles *'), 'Baker{Enter}');
    expect(popup.queryByRole('button', { name: UNDO })).not.toBeInTheDocument();
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    await user.type(popup.getByLabelText('Skills'), 'OSINT{Enter}');
    await user.click(popup.getByRole('button', { name: UNDO }));
    expect(popup.getByText('Baker')).toBeVisible();
    expect(popup.queryByText('OSINT')).not.toBeInTheDocument();
    expect(popup.queryByRole('button', { name: UNDO })).not.toBeInTheDocument();
  });

  test('picked after changing another loses neither set of earlier answers', async () => {
    const { user, popup } = await openProfile(EMPTY_PROFILE);
    await user.type(popup.getByLabelText('Target job titles *'), 'Baker{Enter}');
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    await user.type(popup.getByLabelText('Skills'), 'OSINT{Enter}');
    await user.click(popup.getByRole('radio', { name: /Nursing/ }));
    await user.click(popup.getByRole('radio', { name: /My settings/ }));
    expect(popup.getByText('OSINT')).toBeInTheDocument();
    await user.click(popup.getByRole('button', { name: UNDO }));
    expect(popup.getByText('Baker')).toBeVisible();
  });

  test('picked again to drop an unsaved change closes without a question', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, fetch, popup } = await openProfile(ON_CTI);
    await user.type(popup.getByLabelText('Skills'), 'OSINT{Enter}');
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(confirm).not.toHaveBeenCalled();
    expect(listSaves(fetch)).toEqual([]);
  });

  test('can be widened from its own companies to all of them', async () => {
    const { user, fetch, popup } = await openProfile(CUSTOMIZED, [SAVE_OK]);
    await user.click(popup.getByRole('checkbox', { name: ONLY_CTI_COMPANIES }));
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(screen.getByRole('complementary', { name: 'Run Stats' })).toBeVisible();
    expect(readSentBody(fetch, 'PUT')).toMatchObject({ skills: ['OSINT'], preset_id: null });
  });

  test('is no longer marked while its company list is off', async () => {
    const { user, popup } = await openProfile(ON_CTI);
    const companies = popup.getByRole('checkbox', { name: ONLY_CTI_COMPANIES });
    expect(companies).toBeChecked();
    await user.click(companies);
    expect(popup.getByRole('radio', { name: /My settings/ })).toBeChecked();
    await user.click(companies);
    expect(popup.getByRole('radio', { name: /CTI/ })).toBeChecked();
  });

  test('without a company list has no company checkbox', async () => {
    const { user, popup } = await openProfile(EMPTY_PROFILE);
    await user.click(popup.getByRole('radio', { name: /Nursing/ }));
    expect(popup.queryByRole('checkbox', { name: /Search only/ })).not.toBeInTheDocument();
  });

  test.each([
    ['the user’s own profile', OWN],
    ['a customized preset', CUSTOMIZED],
  ])('asks before it replaces %s', async (_what, profile) => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, fetch, popup } = await openProfile(profile, [SAVE_OK]);
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    expect(confirm).toHaveBeenCalledWith(
      expect.stringContaining('Your current answers will be lost'),
    );
    expect(listSaves(fetch)).toEqual([]);
    confirm.mockReturnValue(true);
    await user.click(popup.getByRole('button', { name: SAVE_AGAIN }));
    await expectPopupClosed();
    expect(listSaves(fetch)).toEqual(['/api/profile']);
  });

  test('asks before it replaces what a new user typed', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, fetch, popup } = await openProfile(EMPTY_PROFILE);
    await user.type(popup.getByLabelText('Summary'), 'My words');
    await user.click(popup.getByRole('radio', { name: /CTI/ }));
    await user.click(popup.getByRole('button', { name: SAVE_FIRST }));
    expect(confirm).toHaveBeenCalledOnce();
    expect(listSaves(fetch)).toEqual([]);
  });

  test.each([
    ['a blank new user', EMPTY_PROFILE, SAVE_FIRST],
    ['a user on another untouched preset', ON_CTI, SAVE_AGAIN],
  ])('is saved without a question for %s', async (_who, profile, saveButton) => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const { user, fetch, popup } = await openProfile(profile, [SAVE_OK]);
    await user.click(popup.getByRole('radio', { name: /Nursing/ }));
    await user.click(popup.getByRole('button', { name: saveButton }));
    await expectPopupClosed();
    expect(confirm).not.toHaveBeenCalled();
    expect(readSentBody(fetch, 'PUT')).toMatchObject({ preset_id: NURSING.id });
  });

  test.each([
    ['shows what the user saved in another tab', '', 'From the other tab'],
    ['keeps unsaved changes when another tab saves', 'My words', 'My words'],
  ])('%s', async (_what, typed, shown) => {
    const { user, queryClient, popup } = await openProfile(ON_CTI);
    if (typed) await user.type(popup.getByLabelText('Summary'), typed);
    fakeApi([
      { path: '/api/auth/me', body: makeUser() },
      { path: '/api/profile', body: { ...ON_CTI, summary: 'From the other tab', version: 5 } },
      { path: '/api/presets', body: [CTI] },
    ]);
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    await waitFor(() =>
      expect(queryClient.getQueryData(['profile', 'user-1'])).toMatchObject({ version: 5 }),
    );
    await waitFor(() => expect(popup.getByLabelText('Summary')).toHaveValue(shown));
  });
});
