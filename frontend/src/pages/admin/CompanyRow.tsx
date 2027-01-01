import { PLATFORM_LABELS } from '../../api/labels';
import type { Company, Preset } from '../../api/types';
import { CompanyActions } from './CompanyActions';
import { COMPANY_COLUMNS } from './companyColumns';
import { LastResult } from './LastResult';
import { PresetMembershipAction } from './PresetMembershipAction';
import type { PresetView } from './presetView';
import styles from './admin.module.css';

export interface CompanyRowProps {
  company: Company;
  presets: readonly Preset[];
  view: PresetView | undefined;
  onEdit: (company: Company) => void;
}

export function CompanyRow({ company, presets, view, onEdit }: CompanyRowProps) {
  return (
    <tr>
      <td data-label={COMPANY_COLUMNS.name}>{company.name}</td>
      <td data-label={COMPANY_COLUMNS.platform}>{PLATFORM_LABELS[company.platform]}</td>
      <td data-label={COMPANY_COLUMNS.boardId}>{company.board_id}</td>
      <td data-label={COMPANY_COLUMNS.active}>{company.is_active ? 'On' : 'Off'}</td>
      <td data-label={COMPANY_COLUMNS.presets}>
        <PresetTags company={company} presets={presets} />
      </td>
      <td data-label={COMPANY_COLUMNS.lastResult}>
        <LastResult result={company.last_run} />
      </td>
      <td data-label={COMPANY_COLUMNS.actions}>
        {view ? (
          <PresetMembershipAction company={company} view={view} />
        ) : (
          <CompanyActions company={company} onEdit={onEdit} />
        )}
      </td>
    </tr>
  );
}

function PresetTags({ company, presets }: { company: Company; presets: readonly Preset[] }) {
  const tags = [];
  for (const preset of presets) {
    if (!company.preset_ids.includes(preset.id)) continue;
    tags.push(
      <span key={preset.id} className={styles.tag}>
        {preset.name}
      </span>,
    );
  }
  return tags.length ? <div className={styles.tags}>{tags}</div> : 'None';
}
