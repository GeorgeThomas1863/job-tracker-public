import type { APIRequestContext } from '@playwright/test';
import type { JobPage } from '../src/api/types';
import { logIn } from './support/accounts';
import { APP_URL, ORIGIN_HEADERS } from './support/env';
import { expectTotal } from './support/pages';
import { expect, test } from './support/test';

test("one user never sees another user's jobs, scores or notes (AC-6)", async ({
  page,
  playwright,
  expectedErrors,
}) => {
  expectedErrors.push(/status of 404 .*\/api\/jobs\/\d+$/);
  const nurse = await playwright.request.newContext({ baseURL: APP_URL });
  await logIn(nurse, 'nurse');
  const nurseJobId = await findAppliedJobId(nurse);
  await logIn(page.request, 'accountant');

  await page.goto(`/jobs?job=${nurseJobId}`);
  await expect(page.getByRole('dialog').getByRole('alert')).toHaveText(
    `Job ${nurseJobId} not found`,
  );
  await expect(page.getByText('Private note from the nurse')).toHaveCount(0);

  await page.goto('/jobs?search=Nurse&min_score=0&show_closed=true');
  await expectTotal(page, 0);
  const patch = await page.request.patch(`/api/jobs/${nurseJobId}`, {
    data: { notes: 'overwritten' },
    headers: ORIGIN_HEADERS,
  });
  expect(patch.status()).toBe(404);
  await nurse.dispose();
});

async function findAppliedJobId(session: APIRequestContext): Promise<number> {
  const response = await session.get('/api/jobs?status=applied');
  const [job] = ((await response.json()) as JobPage).items;
  if (!job) throw new Error('The demo nurse has no applied job');
  return job.id;
}
