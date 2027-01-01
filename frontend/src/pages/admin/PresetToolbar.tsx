import type { CompanyFilterValues } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { confirmBulkChange } from './confirmPresetChange';
import type { PresetView } from './presetView';
import { useChangePresetCompanies, useIsCompanyChanging } from './useCompanies';
import styles from './admin.module.css';

interface PresetToolbarProps {
  view: PresetView;
  filters: CompanyFilterValues;
  // Undefined while the matching companies load.
  matchCount: number | undefined;
  onView: (isListed: boolean) => void;
}

export function PresetToolbar({ view, filters, matchCount, onView }: PresetToolbarProps) {
  const { preset, isListed } = view;
  const change = useChangePresetCompanies(preset.id);
  const isChanging = useIsCompanyChanging();

  function changeAllMatching(count: number) {
    if (confirmBulkChange(view, count)) change.mutate({ ...filters, on_preset: !isListed });
  }

  return (
    <>
      {preset.company_count === 0 && (
        <Notice tone="warning">
          {preset.name} has no company list, so it searches all companies.
        </Notice>
      )}
      <div className={styles.actions}>
        <Button
          variant={isListed ? 'primary' : 'secondary'}
          aria-pressed={isListed}
          onClick={() => onView(true)}
        >
          On {preset.name}
        </Button>
        <Button
          variant={isListed ? 'secondary' : 'primary'}
          aria-pressed={!isListed}
          onClick={() => onView(false)}
        >
          Not on {preset.name}
        </Button>
        {matchCount ? (
          <Button
            variant="secondary"
            busy={change.isPending}
            disabled={isChanging}
            onClick={() => changeAllMatching(matchCount)}
          >
            {isListed ? 'Remove' : 'Add'} all {matchCount}
          </Button>
        ) : null}
      </div>
      <FormError error={change.error} />
    </>
  );
}
