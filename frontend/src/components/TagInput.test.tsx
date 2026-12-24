import { useState } from 'react';
import { screen } from '@testing-library/react';
import { renderApp } from '../test/render';
import { TagInput } from './TagInput';

test('adds phrases with Enter, comma and paste, removes words and prevents duplicates', async () => {
  const { user } = renderApp(<Tags />);
  const input = screen.getByRole('textbox', { name: 'Skills' });
  await user.type(input, 'Research{Enter}Research,Writing,');
  expect(screen.getAllByRole('button', { name: 'Remove Research' })).toHaveLength(1);
  await user.click(input);
  await user.paste('Analysis, SQL\nPython');
  expect(screen.getByRole('button', { name: 'Remove SQL' })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Remove Python' })).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Remove Research' }));
  expect(screen.queryByRole('button', { name: 'Remove Research' })).not.toBeInTheDocument();
});

function Tags() {
  const [value, setValue] = useState<string[]>([]);
  return <TagInput label="Skills" value={value} onChange={setValue} />;
}
