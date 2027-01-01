import { STATUS_LABELS } from '../../api/labels';
import type { CategoryPoints, JobSort, JobStatus } from '../../api/types';

export const JOB_COLUMNS: Record<JobSort, string> = {
  status: 'Status',
  posted: 'Date Posted',
  score: 'Total',
  company: 'Company',
  title: 'Title',
  salary: 'Salary',
  location: 'Location',
};

export const SCORE_CATEGORIES: readonly {
  field: keyof CategoryPoints;
  label: string;
  heading: string;
  maximum: number;
}[] = [
  { field: 'role_fit', label: 'Role fit', heading: 'Align', maximum: 50 },
  { field: 'salary', label: 'Salary', heading: 'Pay', maximum: 20 },
  { field: 'company', label: 'Company and industry', heading: 'Sect', maximum: 10 },
  { field: 'location', label: 'Location', heading: 'Loc', maximum: 10 },
  { field: 'seniority', label: 'Seniority', heading: 'Senior', maximum: 10 },
];

export function makeStatusOptions(statuses: readonly JobStatus[], emptyLabel: string) {
  const options = [{ value: '', label: emptyLabel }];
  for (const status of statuses) options.push({ value: status, label: STATUS_LABELS[status] });
  return options;
}
