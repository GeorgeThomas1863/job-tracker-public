import { useState } from 'react';
import { useSearchParams } from 'react-router';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { Pagination } from '../../components/Pagination';
import { SelectField } from '../../components/SelectField';
import { Spinner } from '../../components/Spinner';
import { usePresets } from '../profile/useProfile';
import { makePresetOptions } from './presetOptions';
import { RunHistory } from './RunHistory';
import { StopRunButton } from './StopRunButton';
import { findActiveRun, useRuns, useStartRun } from './useRuns';
import styles from './admin.module.css';

export default function RunsPage() {
  const [params, setParams] = useSearchParams();
  const history = useRuns(Number(params.get('page')) || 1);
  const newest = useRuns(1);
  const [presetId, setPresetId] = useState<number | null>(null);
  const start = useStartRun(presetId);
  const { data: presets = [], error: presetsError } = usePresets();
  const active = findActiveRun(newest.data?.items);
  return (
    <section>
      <h1>Runs</h1>
      <div className={styles.actions}>
        <SelectField
          label="Companies to scrape"
          options={makePresetOptions(presets)}
          value={String(presetId ?? '')}
          onChange={(event) => setPresetId(Number(event.target.value) || null)}
        />
        <Button
          busy={start.isPending}
          disabled={!newest.data || Boolean(active)}
          onClick={() => start.mutate()}
        >
          Start run
        </Button>
        {active && <StopRunButton run={active} />}
      </div>
      {active && <Notice>Run {active.id} is active.</Notice>}
      <FormError error={presetsError} />
      <FormError error={start.error} />
      <FormError error={history.error} />
      {history.isPending && <Spinner />}
      {history.data && (
        <>
          <RunHistory runs={history.data.items} presets={presets} />
          {history.data.total === 0 && <p>No runs yet.</p>}
          <Pagination
            data={history.data}
            onPageChange={(page) => setParams({ page: String(page) })}
          />
        </>
      )}
    </section>
  );
}
