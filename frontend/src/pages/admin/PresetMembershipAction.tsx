import type { Company } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { confirmCompanyPresets } from './confirmPresetChange';
import { togglePreset } from './togglePreset';
import type { PresetView } from './presetView';
import { useIsCompanyChanging, useUpdateCompany } from './useCompanies';

export function PresetMembershipAction({ company, view }: { company: Company; view: PresetView }) {
  const update = useUpdateCompany(company.id);
  const isChanging = useIsCompanyChanging();
  const label = view.isListed ? 'Remove' : 'Add';

  function changeMembership() {
    const preset_ids = togglePreset(company.preset_ids, view.preset.id);
    if (confirmCompanyPresets([view.preset], company.preset_ids, preset_ids))
      update.mutate({ preset_ids });
  }

  return (
    <>
      <Button
        variant="secondary"
        busy={update.isPending}
        disabled={isChanging}
        aria-label={`${label} ${company.name}`}
        onClick={changeMembership}
      >
        {label}
      </Button>
      <FormError error={update.error} />
    </>
  );
}
