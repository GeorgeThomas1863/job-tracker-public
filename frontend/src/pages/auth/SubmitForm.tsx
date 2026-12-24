import type { ReactNode } from 'react';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';

interface SubmitFormProps {
  submitLabel: string;
  busy: boolean;
  error: Error | null;
  onSubmit: (fields: FormData, form: HTMLFormElement) => void;
  children: ReactNode;
}

export default function SubmitForm({
  submitLabel,
  busy,
  error,
  onSubmit,
  children,
}: SubmitFormProps) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(new FormData(event.currentTarget), event.currentTarget);
      }}
    >
      <fieldset disabled={busy}>{children}</fieldset>
      <FormError error={error} />
      <Button type="submit" busy={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}
