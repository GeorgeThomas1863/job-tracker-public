import { screen, waitFor } from '@testing-library/react';
import { makeBoardResult, makeCompany, makePage } from '../../test/builders';
import { fakeApi, readSentBody } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import CompaniesPage from './CompaniesPage';

const LIST = { path: '/api/admin/companies?page=1', body: makePage([]) };

async function openForm() {
  const rendered = renderApp(<CompaniesPage />);
  await rendered.user.click(screen.getByRole('button', { name: 'Add company' }));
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
    fakeApi([LIST]);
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
      fakeApi([LIST]);
      const { user } = await openForm();
      await user.selectOptions(screen.getByLabelText('Platform'), platform);
      expect(screen.queryByLabelText('Host')).not.toBeInTheDocument();
    },
  );

  it('saves a company without a host where none is used', async () => {
    const fetch = fakeApi([
      LIST,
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
    });
  });
});

describe('company list', () => {
  it('shows the last error and the test result in place', async () => {
    const lastRun = makeBoardResult({ status: 'failed', error: 'Timed out' });
    const company = makeCompany({ last_run: lastRun });
    fakeApi([
      { path: LIST.path, body: makePage([company]) },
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
