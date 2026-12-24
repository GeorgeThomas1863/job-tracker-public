import type { Platform } from '../../api/types';
import { SelectField } from '../../components/SelectField';
import { TextField } from '../../components/TextField';
import type { CompanyFormValues } from './companyForm';
import { PLATFORM_HELP } from './platformHelp';
import { makePlatformOptions } from './platformOptions';

export function CompanyFields({
  form,
  onChange,
}: {
  form: CompanyFormValues;
  onChange: (changes: Partial<CompanyFormValues>) => void;
}) {
  const help = PLATFORM_HELP[form.platform];
  return (
    <>
      <TextField
        label="Name"
        required
        value={form.name}
        onChange={(event) => onChange({ name: event.target.value })}
      />
      <SelectField
        label="Platform"
        options={makePlatformOptions()}
        value={form.platform}
        onChange={(event) => onChange({ platform: event.target.value as Platform })}
      />
      <TextField
        label="Board ID"
        required
        hint={help.boardId}
        value={form.board_id}
        onChange={(event) => onChange({ board_id: event.target.value })}
      />
      {help.host && (
        <TextField
          label="Host"
          required
          hint={help.host}
          value={form.host}
          onChange={(event) => onChange({ host: event.target.value })}
        />
      )}
      <TextField
        label="Careers link (optional)"
        type="url"
        value={form.careers_url}
        onChange={(event) => onChange({ careers_url: event.target.value })}
      />
    </>
  );
}
