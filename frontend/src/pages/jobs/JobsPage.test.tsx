import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { useLocation } from 'react-router';
import { fakeApi, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import ApplicationsPage from './ApplicationsPage';
import { makeJob, makePage, makeSummary } from '../../test/builders';
import JobsPage from './JobsPage';
import { JOB_SUMMARY_KEY } from './useJobs';

const LIST_PATH = '/api/jobs?min_score=20&sort=score&direction=desc&page=1';

function LocationProbe() {
  return <output data-testid="address">{useLocation().search}</output>;
}

function fakeJobs(replies: FakeReply[] = [], summary = makeSummary()) {
  return fakeApi([
    ...replies,
    { path: '/api/jobs/summary', body: summary },
    { path: LIST_PATH, body: makePage([makeJob()]) },
  ]);
}

function renderJobs(route = '/jobs') {
  return renderApp(
    <>
      <JobsPage />
      <LocationProbe />
    </>,
    { route },
  );
}

function countSaves(fetch: ReturnType<typeof fakeApi>) {
  let saves = 0;
  for (const [, init] of fetch.mock.calls) {
    if (init?.method === 'PATCH') saves += 1;
  }
  return saves;
}

function address() {
  return screen.getByTestId('address').textContent;
}

describe('job list web address', () => {
  it('asks the server for the filters, sort and page in the address', async () => {
    const path =
      '/api/jobs?search=nurse&status=applied&min_score=40&remote_only=true&posted_within_days=7&sort=title&direction=asc&page=2';
    fakeJobs([{ path, body: makePage([makeJob()]) }]);
    renderJobs(
      '/jobs?search=nurse&status=applied&min_score=40&remote_only=true&posted_within_days=7&sort=title&direction=asc&page=2',
    );
    expect(await screen.findByText('Ward Nurse')).toBeInTheDocument();
    expect(screen.getByLabelText('Search title or company')).toHaveValue('nurse');
    expect(screen.getByLabelText('Remote only')).toBeChecked();
  });

  it('writes a changed filter to the address and returns to page 1', async () => {
    fakeJobs([
      { path: '/api/jobs?min_score=20&sort=score&direction=desc&page=3', body: makePage([]) },
      {
        path: '/api/jobs?min_score=20&remote_only=true&sort=score&direction=desc&page=1',
        body: makePage([]),
      },
    ]);
    const { user } = renderJobs('/jobs?page=3');
    await user.click(screen.getByLabelText('Remote only'));
    expect(address()).toBe('?remote_only=true');
  });

  it('waits for typing to stop before searching', async () => {
    const fetch = fakeJobs([
      {
        path: '/api/jobs?search=icu&min_score=20&sort=score&direction=desc&page=1',
        body: makePage([]),
      },
    ]);
    const { user } = renderJobs();
    await user.type(screen.getByLabelText('Search title or company'), 'icu');
    await waitFor(() => expect(address()).toBe('?search=icu'));
    expect(fetch.mock.calls.filter(([url]) => String(url).includes('search='))).toHaveLength(1);
  });

  it('leaves an emptied minimum score box alone until it loses focus', async () => {
    fakeJobs();
    const { user } = renderJobs();
    const box = screen.getByLabelText('Minimum score');
    await user.clear(box);
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(box).toHaveValue(null);
    await user.tab();
    expect(box).toHaveValue(20);
  });
});

describe('job panel', () => {
  it('opens from the keyboard and shows the score, description and safe link', async () => {
    fakeJobs([{ path: '/api/jobs/7', body: makeJob() }]);
    const { user } = renderJobs();
    (await screen.findByRole('button', { name: 'Ward Nurse' })).focus();
    await user.keyboard('{Enter}');
    const panel = await screen.findByRole('dialog');
    expect(address()).toBe('?job=7');
    expect(await within(panel).findByText('40 of 50')).toBeInTheDocument();
    expect(within(panel).getByText('Unknown')).toBeInTheDocument();
    expect(within(panel).queryByText('Remote')).not.toBeInTheDocument();
    expect(within(panel).getByText(/First line/).textContent).toBe('First line\nSecond line');
    expect(within(panel).getByRole('link', { name: 'Original posting' })).toHaveAttribute(
      'rel',
      'noopener noreferrer',
    );
  });

  it('keeps the typed notes and says so when saving fails', async () => {
    fakeJobs([
      { path: '/api/jobs/7', body: makeJob() },
      { path: '/api/jobs/7', method: 'PATCH', status: 500, body: { detail: 'Server is down' } },
    ]);
    const { user } = renderJobs('/jobs?job=7');
    const notes = await screen.findByLabelText('Notes');
    await user.type(notes, 'Call Friday');
    await user.tab();
    expect(await screen.findByText(/Notes not saved: Server is down/)).toBeInTheDocument();
    expect(notes).toHaveValue('Call Friday');
  });

  it.each([
    ['Notes', 'Call Friday', 'Close'],
    ['Notes', 'Call Friday', 'Back'],
    ['Applied date', '2026-03-04', 'Close'],
    ['Applied date', '2026-03-04', 'Back'],
  ])(
    'keeps unsaved %s "%s" on screen when saving fails on %s, then discards it on the next try',
    async (label, typed, leaveBy) => {
      const fetch = fakeJobs([
        { path: '/api/jobs/7', body: makeJob() },
        { path: '/api/jobs/7', method: 'PATCH', status: 500, body: { detail: 'Server is down' } },
      ]);
      const { user, router } = renderJobs();
      await user.click(await screen.findByRole('button', { name: 'Ward Nurse' }));
      fireEvent.change(await screen.findByLabelText(label), { target: { value: typed } });
      async function leave() {
        if (leaveBy === 'Back') await act(() => router.navigate(-1));
        else await user.click(screen.getByRole('button', { name: 'Close' }));
      }

      await leave();
      expect(
        await screen.findByText(
          `${label} not saved: Server is down. Close again to discard the change.`,
        ),
      ).toBeInTheDocument();
      expect(screen.getByLabelText(label)).toHaveValue(typed);
      expect(address()).toBe('?job=7');

      await leave();
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
      expect(countSaves(fetch)).toBe(1);
    },
  );

  it.each([
    ['Notes', 'Hi', { notes: 'Hi' }],
    ['Applied date', '2026-03-04', { applied_on: '2026-03-04' }],
  ])('saves an unsaved %s when the browser goes back', async (label, typed, saved) => {
    const fetch = fakeJobs([
      { path: '/api/jobs/7', body: makeJob() },
      { path: '/api/jobs/7', method: 'PATCH', body: makeJob(saved) },
    ]);
    const { user, router } = renderJobs();
    await user.click(await screen.findByRole('button', { name: 'Ward Nurse' }));
    const field = await screen.findByLabelText(label);
    if (label === 'Notes') await user.type(field, typed);
    else fireEvent.change(field, { target: { value: typed } });
    expect(fireEvent(window, new Event('beforeunload', { cancelable: true }))).toBe(false);
    await act(() => router.navigate(-1));
    await waitFor(() =>
      expect(fetch.mock.calls.some(([, init]) => init?.body === JSON.stringify(saved))).toBe(true),
    );
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  });

  it('does not reopen a closed job when the browser goes back', async () => {
    fakeJobs([{ path: '/api/jobs/7', body: makeJob() }]);
    const { user, router } = renderJobs();
    await user.click(await screen.findByRole('button', { name: 'Ward Nurse' }));
    await user.click(await screen.findByRole('button', { name: 'Close' }));
    await act(() => router.navigate(-1));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('saves notes when closed with Escape', async () => {
    const fetch = fakeJobs([
      { path: '/api/jobs/7', body: makeJob() },
      { path: '/api/jobs/7', method: 'PATCH', body: makeJob({ notes: 'Hi' }) },
    ]);
    const { user } = renderJobs('/jobs?job=7');
    await user.type(await screen.findByLabelText('Notes'), 'Hi');
    await user.keyboard('{Escape}');
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(fetch.mock.calls.some(([, init]) => init?.body === '{"notes":"Hi"}')).toBe(true);
  });
});

describe('status in the table row', () => {
  it('saves the status and the user’s own date without opening the panel', async () => {
    const list: FakeReply = { path: LIST_PATH, body: makePage([makeJob()]) };
    const fetch = fakeApi([
      { path: '/api/jobs/summary', body: makeSummary() },
      list,
      { path: '/api/jobs/7', method: 'PATCH', body: makeJob({ status: 'applied' }) },
    ]);
    // Late in the evening, where the UTC date can already be the next day.
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date(2026, 0, 5, 23, 30));
    const { user } = renderJobs();
    const select = await screen.findByLabelText('Status for Ward Nurse');
    list.body = makePage([makeJob({ status: 'applied' })]);
    await user.selectOptions(select, 'applied');
    await waitFor(() =>
      expect(fetch.mock.calls.filter(([url]) => String(url) === LIST_PATH)).toHaveLength(2),
    );
    expect(select).toHaveValue('applied');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    const body = '{"status":"applied","local_date":"2026-01-05"}';
    expect(fetch.mock.calls.some(([, init]) => init?.body === body)).toBe(true);
    vi.useRealTimers();
  });

  it('restores the old status when the server refuses', async () => {
    fakeJobs([
      { path: '/api/jobs/7', method: 'PATCH', status: 409, body: { detail: 'Not allowed' } },
    ]);
    const { user } = renderJobs();
    const select = await screen.findByLabelText('Status for Ward Nurse');
    await user.selectOptions(select, 'offer');
    expect(await screen.findByText('Not allowed')).toBeInTheDocument();
    expect(select).toHaveValue('');
  });
});

describe('notices above the table', () => {
  it.each([
    [
      { limit_reached: true, is_matching: true, waiting: 12 },
      "Today's AI limit is reached. Jobs waiting: 12.",
    ],
    [{ is_matching: true, waiting: 4 }, 'Scoring your jobs. Jobs waiting: 4.'],
    [{ total_scored: 0 }, 'Nothing found yet.'],
  ])('shows one notice for %o', async (changes, message) => {
    fakeJobs([], makeSummary(changes));
    renderJobs();
    await screen.findByText('Ward Nurse');
    await waitFor(() => expect(screen.getByText(message, { exact: false })).toBeInTheDocument());
    expect(screen.getAllByText(/AI limit|Scoring your jobs|Nothing found/)).toHaveLength(1);
  });
});

describe('while scoring runs', () => {
  it('reloads the open list when more jobs are scored and when scoring ends', async () => {
    const summary: FakeReply = {
      path: '/api/jobs/summary',
      body: makeSummary({ is_matching: true }),
    };
    const list: FakeReply = { path: LIST_PATH, body: makePage([makeJob()]) };
    fakeApi([summary, list]);
    const { queryClient } = renderJobs();
    await screen.findByText('Scoring your jobs.', { exact: false });
    await screen.findByText('Ward Nurse');

    list.body = makePage([makeJob({ title: 'Charge Nurse' })]);
    summary.body = makeSummary({ is_matching: true, total_scored: 2 });
    await queryClient.invalidateQueries({ queryKey: [JOB_SUMMARY_KEY] });
    expect(await screen.findByText('Charge Nurse')).toBeInTheDocument();

    list.body = makePage([makeJob({ title: 'Night Nurse' })]);
    summary.body = makeSummary({ total_scored: 2 });
    await queryClient.invalidateQueries({ queryKey: [JOB_SUMMARY_KEY] });
    expect(await screen.findByText('Night Nurse')).toBeInTheDocument();
  });
});

describe('applications view', () => {
  it('lists only active applications at any score', async () => {
    fakeApi([
      { path: '/api/jobs/summary', body: makeSummary() },
      {
        path: '/api/jobs?min_score=0&active_only=true&sort=score&direction=desc&page=1',
        body: makePage([makeJob({ status: 'offer' })]),
      },
    ]);
    renderApp(<ApplicationsPage />, { route: '/applications?min_score=90' });
    expect(await screen.findByLabelText('Status for Ward Nurse')).toHaveValue('offer');
    expect(screen.queryByLabelText('Minimum score')).not.toBeInTheDocument();
  });
});
