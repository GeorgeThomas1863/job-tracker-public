import { useState } from 'react';
import { Field, type FieldProps } from './Field';
import { TagEntry } from './TagEntry';
import { TagList } from './TagList';

type TagInputProps = FieldProps & {
  value: readonly string[];
  onChange: (value: string[]) => void;
};

export function TagInput({
  label,
  hint = 'Use Enter or a comma to add a word or phrase.',
  value,
  onChange,
}: TagInputProps) {
  const [draft, setDraft] = useState('');
  function addWords(text: string) {
    onChange(mergeWords(value, text));
    setDraft('');
  }
  return (
    <Field label={label} hint={hint}>
      {(control) => (
        <>
          <TagList label={label} words={value} onChange={onChange} />
          <TagEntry {...control} draft={draft} onDraftChange={setDraft} onAdd={addWords} />
        </>
      )}
    </Field>
  );
}

function mergeWords(current: readonly string[], text: string): string[] {
  const words = [...current];
  const seen = new Set<string>();
  for (const word of current) seen.add(word.toLocaleLowerCase());
  for (const part of text.split(/[,\r\n]+/)) {
    const word = part.trim();
    if (!word || seen.has(word.toLocaleLowerCase())) continue;
    words.push(word);
    seen.add(word.toLocaleLowerCase());
  }
  return words;
}
