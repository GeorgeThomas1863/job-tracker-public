import { useState } from 'react';
import { screen, waitFor } from '@testing-library/react';
import { renderApp } from '../test/render';
import { Dialog } from './Dialog';

test('moves focus inside, traps Tab, closes with Escape and restores the opener', async () => {
  const { user } = renderApp(<DialogExample />);
  const opener = screen.getByRole('button', { name: 'Open' });
  await user.click(opener);
  expect(screen.getByRole('dialog', { name: 'Confirm' })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus();
  await user.tab({ shift: true });
  expect(screen.getByRole('button', { name: 'Save' })).toHaveFocus();
  await user.tab();
  expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus();
  await user.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  await waitFor(() => expect(opener).toHaveFocus());
});

function DialogExample() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open</button>
      <Dialog open={open} title="Confirm" onClose={() => setOpen(false)}>
        <button>Save</button>
      </Dialog>
    </>
  );
}
