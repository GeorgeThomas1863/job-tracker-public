import { screen, waitFor } from '@testing-library/react';
import { makePage, makePreset, makeRun } from '../../test/builders';
import { fakeApi, readSentBody, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import RunsPage from './RunsPage';

const RUN = makeRun();
const PRESETS = { path: '/api/presets', body: [makePreset()] };

describe('scrape runs', () => {
  it('starts a run and then offers no second start', async () => {
    const list: FakeReply = { path: '/api/admin/runs?page=1', body: makePage([]) };
    fakeApi([list, PRESETS, { path: '/api/admin/runs', method: 'POST', status: 201, body: RUN }]);
    const { user } = renderApp(<RunsPage />);
    const start = screen.getByRole('button', { name: 'Start run' });
    await waitFor(() => expect(start).toBeEnabled());
    list.body = makePage([RUN]);
    await user.click(start);
    expect(await screen.findByRole('button', { name: 'Stop run' })).toBeEnabled();
    expect(start).toBeDisabled();
  });

  it("scrapes one preset's companies when asked", async () => {
    const list: FakeReply = { path: '/api/admin/runs?page=1', body: makePage([]) };
    const run = { ...RUN, preset_id: 4 };
    const fetch = fakeApi([
      list,
      PRESETS,
      { path: '/api/admin/runs', method: 'POST', status: 201, body: run },
    ]);
    const { user } = renderApp(<RunsPage />);
    await screen.findByRole('option', { name: 'CTI' });
    await user.selectOptions(screen.getByLabelText('Companies to scrape'), 'CTI');
    list.body = makePage([run]);
    await user.click(screen.getByRole('button', { name: 'Start run' }));
    expect(await screen.findByText(/CTI only/)).toBeInTheDocument();
    expect(readSentBody(fetch, 'POST')).toEqual({ preset_id: 4 });
  });

  it('says so when the presets cannot be loaded', async () => {
    fakeApi([
      { path: '/api/admin/runs?page=1', body: makePage([]) },
      { path: '/api/presets', status: 500, body: { detail: 'Presets are unavailable' } },
    ]);
    renderApp(<RunsPage />);
    expect(await screen.findByText('Presets are unavailable')).toBeInTheDocument();
  });

  it('stops the active run', async () => {
    const list: FakeReply = { path: '/api/admin/runs?page=1', body: makePage([RUN]) };
    fakeApi([
      list,
      PRESETS,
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
    fakeApi([
      list,
      PRESETS,
      { path: '/api/admin/runs', method: 'POST', status: 409, body: refusal },
    ]);
    const { user } = renderApp(<RunsPage />);
    const start = screen.getByRole('button', { name: 'Start run' });
    await waitFor(() => expect(start).toBeEnabled());
    list.body = makePage([RUN]);
    await user.click(start);
    expect(await screen.findByRole('button', { name: 'Stop run' })).toBeEnabled();
    expect(screen.getByText('A run is already active')).toBeInTheDocument();
  });
});
