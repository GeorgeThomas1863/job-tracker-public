import {
  DEFAULT_MAX_POSTING_AGE_DAYS,
  DEFAULT_SALARY_CURRENCY,
  type ProfileFields,
} from '../../api/types';
import { PROFILE_FIELDS, type ProfileField, type ProfileValues } from './profileValues';

export const DEFAULTED_FIELDS: ReadonlyMap<ProfileField, unknown> = new Map<ProfileField, unknown>([
  ['remote_only', false],
  ['max_posting_age_days', DEFAULT_MAX_POSTING_AGE_DAYS],
  ['salary_currency', DEFAULT_SALARY_CURRENCY],
]);

interface MergedDraft {
  values: ProfileValues;
  filled: ProfileField[];
}

export function mergeDraft(
  current: ProfileValues,
  draft: ProfileFields,
  touched: ReadonlySet<ProfileField>,
): MergedDraft {
  let values = current;
  const filled: ProfileField[] = [];
  for (const field of PROFILE_FIELDS) {
    if (
      !canFill(current, field, touched) ||
      isBlank(draft[field]) ||
      draft[field] === current[field]
    )
      continue;
    values = { ...values, [field]: draft[field] };
    filled.push(field);
  }
  return { values, filled };
}

function canFill(
  current: ProfileValues,
  field: ProfileField,
  touched: ReadonlySet<ProfileField>,
): boolean {
  if (isBlank(current[field])) return true;
  return !touched.has(field) && DEFAULTED_FIELDS.get(field) === current[field];
}

function isBlank(value: unknown): boolean {
  if (Array.isArray(value)) return value.length === 0;
  return value === null || value === '';
}
