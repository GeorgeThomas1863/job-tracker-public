import { STATUS_LABELS } from '../../api/labels';
import type { CategoryPoints, JobSort, JobStatus } from '../../api/types';

export const JOB_COLUMNS: Record<JobSort, string> = {
  score: 'Score',
  title: 'Title',
  company: 'Company',
  location: 'Location',
  salary: 'Salary',
  posted: 'Posted',
  status: 'Status',
};

export const SCORE_CATEGORIES: readonly {
  field: keyof CategoryPoints;
  label: string;
  maximum: number;
}[] = [
  { field: 'role_fit', label: 'Role fit', maximum: 50 },
  { field: 'salary', label: 'Salary', maximum: 20 },
  { field: 'company', label: 'Company and industry', maximum: 10 },
  { field: 'location', label: 'Location', maximum: 10 },
  { field: 'seniority', label: 'Seniority', maximum: 10 },
];

export function makeStatusOptions(statuses: readonly JobStatus[], emptyLabel: string) {
  const options = [{ value: '', label: emptyLabel }];
  for (const status of statuses) options.push({ value: status, label: STATUS_LABELS[status] });
  return options;
}
