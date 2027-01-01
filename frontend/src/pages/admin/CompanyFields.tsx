import type { Platform, Preset } from '../../api/types';
import { SelectField } from '../../components/SelectField';
import { TextField } from '../../components/TextField';
import type { CompanyFormValues } from './companyForm';
import { PLATFORM_HELP } from './platformHelp';
import { makePlatformOptions } from './platformOptions';
import { PresetChecks } from './PresetChecks';

export function CompanyFields({
  form,
  presets,
  onChange,
}: {
  form: CompanyFormValues;
  presets: readonly Preset[];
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
      <TextField
        label="Home zip code"
        hint="Used when this company's jobs don't say which town they are in."
        inputMode="numeric"
        pattern="[0-9]{5}"
        maxLength={5}
        value={form.home_zip}
        onChange={(event) => onChange({ home_zip: event.target.value })}
      />
      <PresetChecks
        presets={presets}
        chosen={form.preset_ids}
        onChange={(preset_ids) => onChange({ preset_ids })}
      />
    </>
  );
}
