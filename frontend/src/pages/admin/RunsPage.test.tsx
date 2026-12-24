import { screen, waitFor } from '@testing-library/react';
import { makePage, makeRun } from '../../test/builders';
import { fakeApi, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import RunsPage from './RunsPage';

const RUN = makeRun();

describe('scrape runs', () => {
  it('starts a run and then offers no second start', async () => {
    const list: FakeReply = { path: '/api/admin/runs?page=1', body: makePage([]) };
    fakeApi([list, { path: '/api/admin/runs', method: 'POST', status: 201, body: RUN }]);
    const { user } = renderApp(<RunsPage />);
    const start = screen.getByRole('button', { name: 'Start run' });
    await waitFor(() => expect(start).toBeEnabled());
    list.body = makePage([RUN]);
    await user.click(start);
    expect(await screen.findByRole('button', { name: 'Stop run' })).toBeEnabled();
    expect(start).toBeDisabled();
  });

  it('stops the active run', async () => {
    const list: FakeReply = { path: '/api/admin/runs?page=1', body: makePage([RUN]) };
    fakeApi([
      list,
      { path: '/api/admin/runs/5/stop', method: 'POST', body: { ...RUN, status: 'stopping' } },
    ]);
    const { user } = renderApp(<RunsPage />);
    const stop = await screen.findByRole('button', { name: 'Stop run' });
    list.body = makePage([{ ...RUN, status: 'stopping' }]);
    await user.click(stop);
    await waitFor(() => expect(stop).toBeDisabled());
  });

  it('shows the active run after a refused start', async () => {
    const list: FakeReply = { path: '/api/admin/runs?page=1', body: makePage([]) };
    const refusal = { detail: 'A run is already active' };
    fakeApi([list, { path: '/api/admin/runs', method: 'POST', status: 409, body: refusal }]);
    const { user } = renderApp(<RunsPage />);
    const start = screen.getByRole('button', { name: 'Start run' });
    await waitFor(() => expect(start).toBeEnabled());
    list.body = makePage([RUN]);
    await user.click(start);
    expect(await screen.findByRole('button', { name: 'Stop run' })).toBeEnabled();
    expect(screen.getByText('A run is already active')).toBeInTheDocument();
  });
});
