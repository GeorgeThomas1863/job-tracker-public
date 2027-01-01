import { PLATFORMS, type CompanyFilterValues } from '../../api/types';
import { SelectField } from '../../components/SelectField';
import { DelayedField } from '../../components/DelayedField';
import { makePlatformOptions } from './platformOptions';
import styles from './admin.module.css';

const ANY_OPTION = { value: '', label: 'Any' };
const ACTIVE_OPTIONS = [
  ANY_OPTION,
  { value: 'true', label: 'On' },
  { value: 'false', label: 'Off' },
];

export function CompanyFilters({
  filters,
  onChange,
}: {
  filters: CompanyFilterValues;
  onChange: (changes: CompanyFilterValues) => void;
}) {
  return (
    <div role="search" className={styles.actions}>
      <DelayedField
        label="Search companies"
        type="search"
        value={filters.search ?? ''}
        onCommit={(search) => onChange({ search: search || undefined })}
      />
      <SelectField
        label="Platform filter"
        options={[ANY_OPTION, ...makePlatformOptions()]}
        value={filters.platform ?? ''}
        onChange={(event) =>
          onChange({ platform: PLATFORMS.find((platform) => platform === event.target.value) })
        }
      />
      <SelectField
        label="Active filter"
        options={ACTIVE_OPTIONS}
        value={String(filters.is_active ?? '')}
        onChange={(event) =>
          onChange({
            is_active: event.target.value === '' ? undefined : event.target.value === 'true',
          })
        }
      />
    </div>
  );
}
