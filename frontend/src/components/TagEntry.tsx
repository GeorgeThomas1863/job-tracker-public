import type { ClipboardEvent, InputHTMLAttributes, KeyboardEvent } from 'react';

type TagEntryProps = InputHTMLAttributes<HTMLInputElement> & {
  draft: string;
  onDraftChange: (draft: string) => void;
  onAdd: (text: string) => void;
};

export function TagEntry({ draft, onDraftChange, onAdd, ...props }: TagEntryProps) {
  function addOnKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing || (event.key !== 'Enter' && event.key !== ',')) return;
    event.preventDefault();
    onAdd(draft);
  }
  function addOnPaste(event: ClipboardEvent<HTMLInputElement>) {
    event.preventDefault();
    const input = event.currentTarget;
    const text =
      draft.slice(0, input.selectionStart ?? draft.length) +
      event.clipboardData.getData('text') +
      draft.slice(input.selectionEnd ?? draft.length);
    onAdd(text);
  }
  return (
    <input
      {...props}
      value={draft}
      onChange={(event) => onDraftChange(event.target.value)}
      onKeyDown={addOnKey}
      onPaste={addOnPaste}
      onBlur={() => {
        if (draft.trim()) onAdd(draft);
      }}
    />
  );
}
