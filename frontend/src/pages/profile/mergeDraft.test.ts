import { mergeDraft } from './mergeDraft';
import { readProfileValues, toProfileFields, type ProfileField } from './profileValues';
import { EMPTY_PROFILE } from '../../test/builders';

const EMPTY = readProfileValues(EMPTY_PROFILE);
const DRAFT = {
  ...EMPTY,
  max_posting_age_days: 30,
  target_titles: ['Registered Nurse'],
  countries: ['CA'],
  remote_only: true,
  summary: 'Ten years on wards.',
  salary_currency: 'CAD',
};

test('a draft fills empty fields and untouched defaults, and names them', () => {
  const { values, filled } = mergeDraft(EMPTY, DRAFT, new Set());
  expect(values).toEqual(DRAFT);
  expect(filled).toEqual([
    'target_titles',
    'countries',
    'remote_only',
    'salary_currency',
    'summary',
    'max_posting_age_days',
  ]);
});

test('a draft never replaces what the user typed or chose, including a default', () => {
  const current = { ...EMPTY, target_titles: ['Accountant'], summary: 'My own words.' };
  const touched = new Set<ProfileField>(['remote_only', 'max_posting_age_days', 'salary_currency']);
  const { values, filled } = mergeDraft(current, DRAFT, touched);
  expect(values).toEqual({ ...current, countries: ['CA'] });
  expect(filled).toEqual(['countries']);
});

test('empty draft values leave the form alone', () => {
  const current = { ...EMPTY, years_experience: 0 };
  expect(mergeDraft(current, toProfileFields(EMPTY), new Set())).toEqual({
    values: current,
    filled: [],
  });
});
