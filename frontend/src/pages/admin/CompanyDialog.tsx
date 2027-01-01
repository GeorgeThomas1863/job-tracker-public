import { useState, type FormEvent } from 'react';
import type { Company, Preset } from '../../api/types';
import { Button } from '../../components/Button';
import { Dialog } from '../../components/Dialog';
import { FormError } from '../../components/FormError';
import { CompanyFields } from './CompanyFields';
import { confirmCompanyPresets } from './confirmPresetChange';
import { buildCompanyBody, readCompanyForm } from './companyForm';
import { useIsCompanyChanging, useSaveCompany } from './useCompanies';

export function CompanyDialog({
  company,
  presets,
  onClose,
}: {
  company?: Company;
  presets: readonly Preset[];
  onClose: () => void;
}) {
  const save = useSaveCompany(company?.id);
  const isChanging = useIsCompanyChanging();
  const [form, setForm] = useState(() => readCompanyForm(company));

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!confirmCompanyPresets(presets, company?.preset_ids ?? [], form.preset_ids)) return;
    save.mutate(buildCompanyBody(form), { onSuccess: onClose });
  }

  return (
    <Dialog open title={company ? `Edit ${company.name}` : 'Add company'} onClose={onClose}>
      <form onSubmit={submit}>
        <CompanyFields
          form={form}
          presets={presets}
          onChange={(changes) => setForm({ ...form, ...changes })}
        />
        <FormError error={save.error} />
        <Button type="submit" busy={save.isPending} disabled={isChanging}>
          Save
        </Button>
      </form>
    </Dialog>
  );
}
