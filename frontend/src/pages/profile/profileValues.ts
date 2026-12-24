import {
  DEFAULT_MAX_POSTING_AGE_DAYS,
  DEFAULT_SALARY_CURRENCY,
  type Profile,
  type ProfileFields,
} from '../../api/types';

export type ProfileField = keyof ProfileFields;

// The posting age is null while its input is empty.
export type ProfileValues = Omit<ProfileFields, 'max_posting_age_days'> & {
  max_posting_age_days: number | null;
};

export const FIELD_LABELS: Record<ProfileField, string> = {
  target_titles: 'Target titles',
  title_keywords: 'Title keywords',
  excluded_title_words: 'Words to exclude',
  seniority_levels: 'Seniority',
  countries: 'Countries',
  remote_only: 'Remote jobs only',
  home_location: 'Home location',
  salary_min: 'Minimum yearly pay',
  salary_target: 'Target yearly pay',
  salary_currency: 'Currency',
  summary: 'Summary',
  skills: 'Skills',
  years_experience: 'Years of experience',
  wants: 'What I want',
  avoids: "What I don't want",
  preferred_industries: 'Preferred industries',
  avoided_companies: 'Companies to avoid',
  max_posting_age_days: 'Maximum posting age (days)',
};

// In the order the form shows them.
export const PROFILE_FIELDS = Object.keys(FIELD_LABELS) as ProfileField[];

export function readProfileValues(profile: Profile): ProfileValues {
  const values: Partial<Record<ProfileField, unknown>> = {};
  for (const field of PROFILE_FIELDS) values[field] = profile[field];
  return values as ProfileValues;
}

export function toProfileFields(values: ProfileValues): ProfileFields {
  return {
    ...values,
    max_posting_age_days: values.max_posting_age_days ?? DEFAULT_MAX_POSTING_AGE_DAYS,
    salary_currency: values.salary_currency || DEFAULT_SALARY_CURRENCY,
  };
}
