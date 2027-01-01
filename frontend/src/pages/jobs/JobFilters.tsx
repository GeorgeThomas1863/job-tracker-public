import { ACTIVE_STATUSES, JOB_STATUSES, MAX_SCORE, type JobQuery } from '../../api/types';
import { Button } from '../../components/Button';
import { Checkbox } from '../../components/Checkbox';
import { SelectField } from '../../components/SelectField';
import { DelayedField } from '../../components/DelayedField';
import { makeStatusOptions } from './jobDisplay';
import { POSTED_WITHIN_DAYS, type JobFilterValues, type JobView } from './useJobUrl';
import styles from './controls.module.css';

interface JobFiltersProps {
  view: JobView;
  query: JobQuery;
  onChange: (changes: JobFilterValues) => void;
  onClear: () => void;
}

export function JobFilters({ view, query, onChange, onClear }: JobFiltersProps) {
  const applications = view === 'applications';
  return (
    <div role="search" className={styles.filters}>
      <DelayedField
        label="Search title or company"
        className={`${styles.bare} ${styles.search}`}
        placeholder="Company or title…"
        type="search"
        value={query.search ?? ''}
        onCommit={(search) => onChange({ search })}
      />
      <SelectField
        label="Status"
        className={styles.bare}
        options={makeStatusOptions(applications ? ACTIVE_STATUSES : JOB_STATUSES, 'All statuses')}
        value={query.status ?? ''}
        onChange={(event) =>
          onChange({ status: JOB_STATUSES.find((status) => status === event.target.value) })
        }
      />
      {!applications && (
        <DelayedField
          label="Minimum score"
          className={styles.inline}
          type="number"
          min={0}
          max={MAX_SCORE}
          value={String(query.min_score)}
          onCommit={(score) => onChange({ min_score: score === '' ? undefined : Number(score) })}
        />
      )}
      <SelectField
        label="Posted"
        className={styles.bare}
        options={makePostedOptions()}
        value={String(query.posted_within_days ?? '')}
        onChange={(event) =>
          onChange({ posted_within_days: Number(event.target.value) || undefined })
        }
      />
      <Checkbox
        label="Remote only"
        checked={query.remote_only ?? false}
        onChange={(event) => onChange({ remote_only: event.target.checked })}
      />
      {!applications && (
        <Checkbox
          label="Show closed"
          checked={query.show_closed ?? false}
          onChange={(event) => onChange({ show_closed: event.target.checked })}
        />
      )}
      <Checkbox
        label="Show hidden"
        checked={query.show_hidden ?? false}
        onChange={(event) => onChange({ show_hidden: event.target.checked })}
      />
      <Button variant="secondary" onClick={onClear}>
        Clear
      </Button>
    </div>
  );
}

function makePostedOptions() {
  const options = [{ value: '', label: 'Any time' }];
  for (const days of POSTED_WITHIN_DAYS)
    options.push({ value: String(days), label: `Within ${days} days` });
  return options;
}
