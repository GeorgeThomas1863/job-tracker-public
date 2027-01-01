import { act, screen, waitFor, within } from '@testing-library/react';
import { makePage, makeProgress, makeRun, makeSummary, makeUser } from '../../test/builders';
import { fakeApi, holdReply, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import JobsPage from '../jobs/JobsPage';

const LIST = {
  path: '/api/jobs?min_score=20&sort=score&direction=desc&page=1',
  body: makePage([]),
};

function renderDashboard(
  { isAdmin = false, summary = makeSummary() } = {},
  replies: FakeReply[] = [],
) {
  const fetch = fakeApi([
    ...replies,
    { path: '/api/auth/me', body: makeUser({ is_admin: isAdmin }) },
    { path: '/api/jobs/summary', body: summary },
    { path: '/api/admin/runs?page=1', body: makePage([makeRun({ status: 'finished' })]) },
    LIST,
  ]);
  return { ...renderApp(<JobsPage />, { route: '/jobs' }), fetch };
}

async function findPanel() {
  return within(await screen.findByRole('complementary', { name: 'Run Stats' }));
}

test('shows how far scoring is and closes again', async () => {
  const { user } = renderDashboard({
    summary: makeSummary({ is_matching: true, run: makeProgress() }),
  });
  await user.click(await screen.findByRole('button', { name: 'View Run Stats' }));
  const panel = await findPanel();
  expect(await panel.findByText('100/420 · 23%')).toBeVisible();
  expect(panel.getByText('20 pass · 78 fail · 2 error')).toBeVisible();
  expect(panel.getByText('20 graded')).toBeVisible();
  expect(panel.queryByText('ATS Search')).not.toBeInTheDocument();
  await user.click(panel.getByRole('button', { name: 'Close Run Stats' }));
  expect(screen.queryByRole('complementary')).not.toBeInTheDocument();
});

test('re-scoring opens the panel', async () => {
  const { user } = renderDashboard({}, [
    { path: '/api/profile/rescore', method: 'POST', status: 202, body: { queued: 7 } },
  ]);
  await user.click(await screen.findByRole('button', { name: 'Re-score My Jobs' }));
  await findPanel();
});

test('the browser’s Back button closes the panel and stays on the page', async () => {
  const { user, router } = renderDashboard();
  await user.click(await screen.findByRole('button', { name: 'View Run Stats' }));
  await findPanel();
  await act(() => router.navigate(-1));
  expect(screen.queryByRole('complementary')).not.toBeInTheDocument();
  expect(router.state.location.pathname).toBe('/jobs');
});

test('a filter picked while a re-score starts is kept', async () => {
  const { after, release } = holdReply();
  const { user, router } = renderDashboard({}, [
    {
      path: '/api/profile/rescore',
      method: 'POST',
      status: 202,
      body: { queued: 7 },
      after,
    },
    {
      path: '/api/jobs?min_score=20&remote_only=true&sort=score&direction=desc&page=1',
      body: makePage([]),
    },
  ]);
  await user.click(await screen.findByRole('button', { name: 'Re-score My Jobs' }));
  await user.click(screen.getByLabelText('Remote only'));
  release();
  await findPanel();
  expect(router.state.location.search).toBe('?remote_only=true&stats=open');
});

test('an open panel notices a scrape that someone else started', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const runs: FakeReply = {
    path: '/api/admin/runs?page=1',
    body: makePage([makeRun({ status: 'finished' })]),
  };
  const { user } = renderDashboard({ isAdmin: true }, [runs]);
  await user.click(await screen.findByRole('button', { name: 'View Run Stats' }));
  const panel = await findPanel();
  await waitFor(() => expect(panel.getAllByText('Done')).toHaveLength(1));
  runs.body = makePage([makeRun({ id: 6 })]);
  await act(() => vi.advanceTimersByTimeAsync(6000));
  expect(panel.getByText('Running')).toBeVisible();
  vi.useRealTimers();
});

test('an admin starts a scrape of every company and sees its progress', async () => {
  const { user, fetch } = renderDashboard({ isAdmin: true }, [
    { path: '/api/admin/runs', method: 'POST', status: 202, body: makeRun() },
  ]);
  await user.click(await screen.findByRole('button', { name: 'Run ALL' }));
  const panel = await findPanel();
  expect(await panel.findByText('ATS Search')).toBeVisible();
  expect(panel.getByText('9 found · 2 new')).toBeVisible();
  const start = fetch.mock.calls.find(([, init]) => init?.method === 'POST');
  expect(JSON.parse(String(start?.[1]?.body))).toEqual({ preset_id: null });
});

test('a regular user has no Run ALL button', async () => {
  renderDashboard();
  await screen.findByRole('button', { name: 'Edit My Profile' });
  expect(screen.queryByRole('button', { name: 'Run ALL' })).not.toBeInTheDocument();
});
