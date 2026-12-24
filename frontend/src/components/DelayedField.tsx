import { useEffect, useState } from 'react';
import { TextField, type TextFieldProps } from './TextField';

const TYPING_DELAY_MS = 300;

type DelayedFieldProps = Omit<TextFieldProps, 'value' | 'onChange'> & {
  value: string;
  onCommit: (value: string) => void;
};

export function DelayedField({ value, onCommit, ...props }: DelayedFieldProps) {
  const [draft, setDraft] = useState(value);
  const [shownValue, setShownValue] = useState(value);
  if (value !== shownValue) {
    setShownValue(value);
    setDraft(value);
  }
  // An emptied number box is mid-edit: committing it would refill it while the user types.
  const isEmptyNumber = props.type === 'number' && draft === '';
  useEffect(() => {
    if (draft === value || isEmptyNumber) return;
    const timer = setTimeout(() => onCommit(draft), TYPING_DELAY_MS);
    return () => clearTimeout(timer);
  }, [draft, value, isEmptyNumber, onCommit]);

  function commitEmptyNumber() {
    if (!isEmptyNumber) return;
    setDraft(value);
    onCommit('');
  }

  return (
    <TextField
      {...props}
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={commitEmptyNumber}
    />
  );
}
