import { screen } from '@testing-library/react';
import { makeUser } from '../../test/builders';
import { fakeApi, type FakeReply } from '../../test/fakeApi';
import { renderApp } from '../../test/render';
import AccountPage from './AccountPage';

const USER = makeUser();

function renderAccount(reply: FakeReply) {
  fakeApi([{ path: '/api/auth/me', body: USER }, reply]);
  return renderApp(<AccountPage />, { route: '/account' });
}

async function changePassword(reply: FakeReply) {
  const { user } = renderAccount(reply);
  expect(await screen.findByText('user@example.test')).toBeVisible();
  await user.type(screen.getByLabelText('Current password'), 'old long password');
  await user.type(screen.getByLabelText('New password'), 'new long password');
  await user.click(screen.getByRole('button', { name: 'Change password' }));
}

test('changing the password confirms it and clears the form', async () => {
  await changePassword({ path: '/api/auth/change-password', method: 'POST', status: 204 });
  expect(await screen.findByText('Password changed. Other sessions have ended.')).toBeVisible();
  expect(screen.getByLabelText('Current password')).toHaveValue('');
});

test('a wrong current password is explained', async () => {
  await changePassword({
    path: '/api/auth/change-password',
    method: 'POST',
    status: 422,
    body: { detail: 'Current password is wrong' },
  });
  expect(await screen.findByRole('alert')).toHaveTextContent('Current password is wrong');
});
