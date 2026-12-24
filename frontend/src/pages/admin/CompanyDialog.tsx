import { useState, type FormEvent } from 'react';
import type { Company } from '../../api/types';
import { Button } from '../../components/Button';
import { Dialog } from '../../components/Dialog';
import { FormError } from '../../components/FormError';
import { CompanyFields } from './CompanyFields';
import { buildCompanyBody, readCompanyForm } from './companyForm';
import { useSaveCompany } from './useCompanies';

export function CompanyDialog({ company, onClose }: { company?: Company; onClose: () => void }) {
  const save = useSaveCompany(company?.id);
  const [form, setForm] = useState(() => readCompanyForm(company));

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(buildCompanyBody(form), { onSuccess: onClose });
  }

  return (
    <Dialog open title={company ? `Edit ${company.name}` : 'Add company'} onClose={onClose}>
      <form onSubmit={submit}>
        <CompanyFields form={form} onChange={(changes) => setForm({ ...form, ...changes })} />
        <FormError error={save.error} />
        <Button type="submit" busy={save.isPending}>
          Save
        </Button>
      </form>
    </Dialog>
  );
}
