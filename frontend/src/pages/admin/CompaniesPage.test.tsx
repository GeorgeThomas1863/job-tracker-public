import { screen, waitFor } from '@testing-library/react';
import { vi } from 'vitest';
import { makeBoardResult, makeCompany, makePage, makePreset } from '../../test/builders';
import { countCalls, fakeApi, readSentBody, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import CompaniesPage from './CompaniesPage';

const LIST = { path: '/api/admin/companies?page=1', body: makePage([]) };
const PRESETS = { path: '/api/presets', body: [makePreset({ company_count: 2 })] };

async function openForm() {
  const rendered = renderApp(<CompaniesPage />);
  await rendered.user.click(await screen.findByRole('button', { name: 'Add company' }));
  return rendered;
}

describe('company form', () => {
  it.each([
    ['workday', 'crowdstrike/crowdstrikecareers', 'crowdstrike.wd5.myworkdayjobs.com'],
    ['oracle', 'CX_45001', 'eeho.fa.us2.oraclecloud.com'],
    ['icims', 'amd', 'careers.amd.com'],
    ['phenom', 'us/en', 'careers.pnc.com'],
    ['legacyicims', 'schwab', 'career-schwab.icims.com'],
  ])('explains the board ID and asks for a host for %s', async (platform, boardId, host) => {
    fakeApi([LIST, PRESETS]);
    const { user } = await openForm();
    await user.selectOptions(screen.getByLabelText('Platform'), platform);
    expect(screen.getByLabelText('Board ID')).toHaveAccessibleDescription(
      expect.stringContaining(boardId),
    );
    expect(screen.getByLabelText('Host')).toHaveAccessibleDescription(
      expect.stringContaining(host),
    );
  });

  it.each(['greenhouse', 'comeet', 'successfactors', 'workable', 'avature', 'taleo'])(
    'has no host field for %s',
    async (platform) => {
      fakeApi([LIST, PRESETS]);
      const { user } = await openForm();
      await user.selectOptions(screen.getByLabelText('Platform'), platform);
      expect(screen.queryByLabelText('Host')).not.toBeInTheDocument();
    },
  );

  it('saves a company without a host where none is used', async () => {
    const fetch = fakeApi([
      LIST,
      PRESETS,
      { path: '/api/admin/companies', method: 'POST', status: 201, body: {} },
    ]);
    const { user } = await openForm();
    await user.type(screen.getByLabelText('Name'), 'Anthropic');
    await user.selectOptions(screen.getByLabelText('Platform'), 'greenhouse');
    await user.type(screen.getByLabelText('Board ID'), 'anthropic');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(readSentBody(fetch, 'POST')).toEqual({
      name: 'Anthropic',
      platform: 'greenhouse',
      board_id: 'anthropic',
      host: null,
      careers_url: null,
      home_zip: null,
      preset_ids: [],
    });
  });

  it('puts a company on a preset', async () => {
    const company = makeCompany();
    const path = '/api/admin/companies/3';
    const fetch = fakeApi([
      { path: LIST.path, body: makePage([company]) },
      PRESETS,
      { path, method: 'PATCH', body: company },
    ]);
    const { user } = renderApp(<CompaniesPage />);
    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    await user.click(screen.getByRole('checkbox', { name: 'CTI' }));
    await user.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(readSentBody(fetch, 'PATCH')).toMatchObject({ preset_ids: [4] });
  });
});

describe('company list', () => {
  it('shows the last error and the test result in place', async () => {
    const lastRun = makeBoardResult({ status: 'failed', error: 'Timed out' });
    const company = makeCompany({ last_run: lastRun });
    fakeApi([
      { path: LIST.path, body: makePage([company]) },
      PRESETS,
      {
        path: '/api/admin/companies/3/test',
        method: 'POST',
        body: { jobs_found: 2, is_complete: true, sample_titles: ['Engineer'], error: null },
      },
    ]);
    const { user } = renderApp(<CompaniesPage />);
    expect(await screen.findByText('Timed out')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Test' }));
    expect(await screen.findByText('Jobs found: 2')).toBeInTheDocument();
    expect(screen.getByText('Engineer')).toBeInTheDocument();
  });
});

describe('preset lists', () => {
  const ON_CTI = '/api/admin/companies?page=1&preset_id=4';
  const NOT_ON_CTI = `${ON_CTI}&on_preset=false`;
  const BULK = { path: '/api/admin/presets/4/companies', method: 'POST', status: 204 };
  const listed = makeCompany({ preset_ids: [4] });
  const unlisted = makeCompany({ id: 8, name: 'Brightwater' });

  function openCompanies(companyCount: number, isConfirmed = true) {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(isConfirmed);
    const fetch = fakeApi([
      { path: LIST.path, body: makePage([listed, unlisted]) },
      { path: PRESETS.path, body: [makePreset({ company_count: companyCount })] },
      { path: ON_CTI, body: makePage([listed]) },
      { path: NOT_ON_CTI, body: makePage([unlisted]) },
      { path: `${ON_CTI}&search=zzz`, body: makePage([]) },
      { path: '/api/admin/companies/3', method: 'PATCH', body: listed },
      { path: '/api/admin/companies/8', method: 'PATCH', body: unlisted },
      BULK,
    ]);
    return { confirm, fetch, ...renderApp(<CompaniesPage />) };
  }

  it('shows how many companies each preset has, and which have no list', async () => {
    openCompanies(0);
    expect(await screen.findByRole('button', { name: 'CTI no list' })).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: 'All companies 2' })).toBeInTheDocument();
  });

  it('adds one company without asking when the preset already has a list', async () => {
    const { user, fetch, confirm } = openCompanies(1);
    await user.click(await screen.findByRole('button', { name: 'CTI 1' }));
    await user.click(await screen.findByRole('button', { name: 'Not on CTI' }));
    await user.click(await screen.findByRole('button', { name: 'Add Brightwater' }));
    await waitFor(() => expect(readSentBody(fetch, 'PATCH')).toEqual({ preset_ids: [4] }));
    expect(confirm).not.toHaveBeenCalled();
  });

  it('warns that the last removal makes the preset search every company', async () => {
    const { user, fetch, confirm } = openCompanies(1, false);
    await user.click(await screen.findByRole('button', { name: 'CTI 1' }));
    await user.click(await screen.findByRole('button', { name: 'Remove AMD' }));
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('will search all companies'));
    expect(countCalls(fetch, '/api/admin/companies/3')).toBe(0);
  });

  it('warns that the first company limits a preset that searches every company', async () => {
    const { user, confirm } = openCompanies(0, false);
    await user.click(await screen.findByRole('button', { name: 'CTI no list' }));
    await user.click(await screen.findByRole('button', { name: 'Not on CTI' }));
    await user.click(await screen.findByRole('button', { name: 'Add Brightwater' }));
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('will search only 1'));
  });

  it('goes back to the first page when the open one no longer exists', async () => {
    const secondPage: FakeReply = {
      path: '/api/admin/companies?page=2',
      body: { ...makePage([unlisted]), total: 51, page: 2 },
    };
    fakeApi([{ path: LIST.path, body: { ...makePage([listed]), total: 51 } }, PRESETS, secondPage]);
    const { user, queryClient } = renderApp(<CompaniesPage />);
    await user.click(await screen.findByRole('button', { name: 'Next' }));
    await screen.findByText('Brightwater');
    secondPage.body = { ...makePage([]), total: 50, page: 2 };
    await queryClient.invalidateQueries();
    expect(await screen.findByText('AMD')).toBeInTheDocument();
  });

  it('goes back to the first page when no company is left', async () => {
    const firstPage: FakeReply = {
      path: LIST.path,
      body: { ...makePage([listed]), total: 51 },
    };
    const secondPage: FakeReply = {
      path: '/api/admin/companies?page=2',
      body: { ...makePage([unlisted]), total: 51, page: 2 },
    };
    fakeApi([firstPage, PRESETS, secondPage]);
    const { user, queryClient } = renderApp(<CompaniesPage />);
    await user.click(await screen.findByRole('button', { name: 'Next' }));
    await screen.findByText('Brightwater');
    firstPage.body = makePage([]);
    secondPage.body = { ...makePage([]), page: 2 };
    await queryClient.invalidateQueries();
    expect(await screen.findByText(/Page 1 of 1/)).toBeInTheDocument();
  });

  it('holds other removals until the first one has updated the count', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const other = makeCompany({ id: 8, name: 'Brightwater', preset_ids: [4] });
    const presets: FakeReply = { path: PRESETS.path, body: [makePreset({ company_count: 2 })] };
    const onCti: FakeReply = { path: ON_CTI, body: makePage([listed, other]) };
    const respond = fakeApi([
      { path: LIST.path, body: makePage([listed, other]) },
      presets,
      onCti,
      { path: '/api/admin/companies/3', method: 'PATCH', body: listed },
    ]);
    let finishRemoval = () => {};
    const removal = new Promise<void>((resolve) => (finishRemoval = resolve));
    vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'PATCH') await removal;
      return respond(input, init);
    });
    const { user } = renderApp(<CompaniesPage />);
    await user.click(await screen.findByRole('button', { name: 'CTI 2' }));
    await user.click(await screen.findByRole('button', { name: 'Remove AMD' }));
    const removeOther = screen.getByRole('button', { name: 'Remove Brightwater' });
    expect(removeOther).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Remove all 2' })).toBeDisabled();
    presets.body = [makePreset({ company_count: 1 })];
    onCti.body = makePage([other]);
    finishRemoval();
    await waitFor(() => expect(removeOther).toBeEnabled());
    await user.click(removeOther);
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('will search all companies'));
  });

  it('never applies a bulk change to the search from before the last typing', async () => {
    const { user, fetch, confirm } = openCompanies(2);
    await user.click(await screen.findByRole('button', { name: 'CTI 2' }));
    const removeAll = await screen.findByRole('button', { name: 'Remove all 1' });
    await user.type(screen.getByLabelText('Search companies'), 'zzz');
    await user.click(removeAll);
    expect(confirm).not.toHaveBeenCalled();
    expect(countCalls(fetch, BULK.path)).toBe(0);
  });

  it('offers no changes while the preset counts could not be refreshed', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    const presets: FakeReply = { path: PRESETS.path, body: [makePreset({ company_count: 2 })] };
    fakeApi([
      { path: LIST.path, body: makePage([listed]) },
      presets,
      { path: ON_CTI, body: makePage([listed]) },
      { path: '/api/admin/companies/3', method: 'PATCH', body: listed },
    ]);
    const { user } = renderApp(<CompaniesPage />);
    await user.click(await screen.findByRole('button', { name: 'CTI 2' }));
    const remove = await screen.findByRole('button', { name: 'Remove AMD' });
    presets.status = 500;
    presets.body = { detail: 'Presets are unavailable' };
    await user.click(remove);
    expect(await screen.findByRole('alert')).toHaveTextContent('Presets are unavailable');
    expect(screen.queryByRole('button', { name: 'Remove AMD' })).not.toBeInTheDocument();
  });

  it('asks before adding every matching company', async () => {
    const { user, fetch, confirm } = openCompanies(1);
    await user.click(await screen.findByRole('button', { name: 'CTI 1' }));
    await user.click(await screen.findByRole('button', { name: 'Not on CTI' }));
    await screen.findByRole('button', { name: 'Add Brightwater' });
    await user.click(await screen.findByRole('button', { name: 'Add all 1' }));
    expect(confirm).toHaveBeenCalledWith('Add 1 company to CTI?');
    await waitFor(() => expect(readSentBody(fetch, 'POST')).toEqual({ on_preset: true }));
  });
});

test.each(['00011', ''])('company edits save the home zip code as %s', async (zip) => {
  const company = makeCompany({ home_zip: '00014' });
  const fetch = fakeApi([
    { path: LIST.path, body: makePage([company]) },
    PRESETS,
    { path: '/api/admin/companies/3', method: 'PATCH', body: company },
  ]);
  const { user } = renderApp(<CompaniesPage />);
  await user.click(await screen.findByRole('button', { name: 'Edit' }));
  const field = screen.getByLabelText('Home zip code');
  expect(field).toHaveValue('00014');
  expect(field).toHaveAccessibleDescription(
    "Used when this company's jobs don't say which town they are in.",
  );
  await user.clear(field);
  if (zip) await user.type(field, zip);
  await user.click(screen.getByRole('button', { name: 'Save' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(readSentBody(fetch, 'PATCH')).toMatchObject({ home_zip: zip || null });
});
