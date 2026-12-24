import { screen } from '@testing-library/react';
import { renderApp } from '../test/render';
import { SortableHeader } from './SortableHeader';

test('announces the active sort and reverses it with the keyboard', async () => {
  const onSort = vi.fn();
  const { user } = renderApp(
    <table>
      <thead>
        <tr>
          <SortableHeader
            label="Score"
            field="score"
            sort="score"
            direction="desc"
            onSort={onSort}
          />
        </tr>
      </thead>
    </table>,
  );
  expect(screen.getByRole('columnheader')).toHaveAttribute('aria-sort', 'descending');
  await user.tab();
  await user.keyboard('{Enter}');
  expect(onSort).toHaveBeenCalledWith('score', 'asc');
});

test('starts a different column in ascending order', async () => {
  const onSort = vi.fn();
  const { user } = renderApp(
    <table>
      <thead>
        <tr>
          <SortableHeader
            label="Title"
            field="title"
            sort="score"
            direction="desc"
            onSort={onSort}
          />
        </tr>
      </thead>
    </table>,
  );
  await user.click(screen.getByRole('button', { name: /Title/ }));
  expect(onSort).toHaveBeenCalledWith('title', 'asc');
  expect(screen.getByRole('columnheader')).toHaveAttribute('aria-sort', 'none');
});
