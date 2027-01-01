import { screen, waitFor, within } from '@testing-library/react';
import { CONFIRMED_PROFILE, makeJob, makePage, makeSummary, makeUser } from '../../test/builders';
import { countCalls, fakeApi, readSentBody } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import { profileKey } from '../profile/useProfile';
import JobsPage from './JobsPage';
import ApplicationsPage from './ApplicationsPage';

const LIST = '/api/jobs?min_score=20&sort=score&direction=desc&page=1';
const SAVED = { ...CONFIRMED_PROFILE, zip_code: '00011', radius_miles: 25, include_remote: false };

function setup({ error = false, clearing = false } = {}) {
  const list = { path: LIST, body: makePage([makeJob({ distance_miles: 12 })]) };
  const summary = { path: '/api/jobs/summary', body: makeSummary() };
  const fetch = fakeApi([
    { path: '/api/auth/me', body: makeUser() },
    { path: '/api/profile', body: clearing ? SAVED : CONFIRMED_PROFILE },
    {
      path: '/api/profile/distance',
      method: 'PUT',
      status: error ? 422 : 200,
      body: error
        ? { detail: 'No US zip code 99999' }
        : clearing
          ? { ...SAVED, zip_code: null, radius_miles: null }
          : SAVED,
    },
    list,
    summary,
  ]);
  return { ...renderApp(<JobsPage />), fetch, list, summary };
}

test('saving refreshes the jobs and scoring notice and caches the returned profile', async () => {
  const { user, fetch, list, summary, queryClient } = setup();
  await waitFor(() => expect(screen.getByLabelText('Zip code')).toBeEnabled());
  await user.type(screen.getByLabelText('Zip code'), '00011');
  await user.clear(screen.getByLabelText('Miles'));
  await user.type(screen.getByLabelText('Miles'), '25');
  await user.click(screen.getByLabelText('Include remote jobs'));
  expect(await screen.findByText('Bravoton · 12 mi')).toBeVisible();
  list.body = makePage([]);
  summary.body = makeSummary({ is_matching: true, waiting: 3 });
  await user.click(
    within(screen.getByRole('form', { name: 'Distance' })).getByRole('button', { name: 'Save' }),
  );
  expect(await screen.findByText(/Scoring your jobs/)).toBeVisible();
  await waitFor(() => expect(screen.queryByText('Ward Nurse')).not.toBeInTheDocument());
  expect(readSentBody(fetch, 'PUT')).toEqual({
    zip_code: '00011',
    radius_miles: 25,
    include_remote: false,
  });
  expect(queryClient.getQueryData(profileKey('user-1'))).toEqual(SAVED);
  expect(countCalls(fetch, LIST)).toBeGreaterThan(1);
});

test('clearing the zip code sends null for both zip code and miles', async () => {
  const { user, fetch } = setup({ clearing: true });
  await waitFor(() => expect(screen.getByLabelText('Zip code')).toHaveValue('00011'));
  await user.clear(screen.getByLabelText('Zip code'));
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Distance saved.')).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toEqual({
    zip_code: null,
    radius_miles: null,
    include_remote: false,
  });
});

test('clearing the zip code works even with unusable miles', async () => {
  const { user, fetch } = setup({ clearing: true });
  await waitFor(() => expect(screen.getByLabelText('Zip code')).toHaveValue('00011'));
  await user.clear(screen.getByLabelText('Miles'));
  await user.type(screen.getByLabelText('Miles'), '0');
  await user.clear(screen.getByLabelText('Zip code'));
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByText('Distance saved.')).toBeVisible();
  expect(readSentBody(fetch, 'PUT')).toMatchObject({ zip_code: null, radius_miles: null });
});

test('goes back to the first page when a distance leaves fewer pages', async () => {
  const thirdPage = {
    path: LIST.replace('page=1', 'page=3'),
    body: { ...makePage([makeJob({ id: 9, title: 'Far Nurse' })]), total: 101, page: 3 },
  };
  fakeApi([
    { path: '/api/auth/me', body: makeUser() },
    { path: '/api/profile', body: CONFIRMED_PROFILE },
    { path: '/api/profile/distance', method: 'PUT', body: SAVED },
    { path: '/api/jobs/summary', body: makeSummary() },
    { path: LIST, body: makePage([makeJob()]) },
    thirdPage,
  ]);
  const { user, router } = renderApp(<JobsPage />, { route: '/?page=3' });
  await screen.findByText('Far Nurse');
  await waitFor(() => expect(screen.getByLabelText('Zip code')).toBeEnabled());
  thirdPage.body = { ...makePage([]), total: 1, page: 3 };
  await user.type(screen.getByLabelText('Zip code'), '00011');
  await user.click(
    within(screen.getByRole('form', { name: 'Distance' })).getByRole('button', { name: 'Save' }),
  );
  expect(await screen.findByText('Ward Nurse')).toBeVisible();
  expect(router.state.location.search).not.toContain('page');
});

test('a server refusal appears beside the control and leaves the jobs unchanged', async () => {
  const { user, fetch } = setup({ error: true });
  await waitFor(() => expect(screen.getByLabelText('Zip code')).toBeEnabled());
  expect(screen.getByLabelText('Miles')).toHaveValue(30);
  expect(screen.getByLabelText('Include remote jobs')).toBeChecked();
  await user.type(screen.getByLabelText('Zip code'), '99999');
  await user.click(screen.getByRole('button', { name: 'Save' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No US zip code 99999');
  expect(screen.getByText('Ward Nurse')).toBeVisible();
  expect(countCalls(fetch, LIST)).toBe(1);
});

test('applications have no distance control', () => {
  fakeApi([{ path: '/api/jobs/summary', body: makeSummary() }]);
  renderApp(<ApplicationsPage />);
  expect(screen.queryByRole('form', { name: 'Distance' })).not.toBeInTheDocument();
});

test.each([0, 12, null])(
  'the job panel shows distance %s beside the location',
  async (distance) => {
    fakeApi([
      { path: '/api/jobs/summary', body: makeSummary() },
      { path: LIST, body: makePage([makeJob()]) },
      { path: '/api/jobs/7', body: makeJob({ distance_miles: distance }) },
    ]);
    const { user } = renderApp(<JobsPage />);
    await user.click(await screen.findByRole('button', { name: 'Ward Nurse' }));
    const panel = await screen.findByRole('dialog');
    const location = await within(panel).findByText(/Acme Health/);
    expect(location).toHaveTextContent(
      distance === null ? /^Acme Health .*Bravoton$/ : new RegExp(`Bravoton .*${distance} mi`),
    );
    if (distance === null) expect(location).not.toHaveTextContent('mi');
  },
);
