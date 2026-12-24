import type { BoardStatus, JobStatus, Platform, RunStatus, SeniorityLevel } from './types';

export const STATUS_LABELS: Record<JobStatus, string> = {
  applied: 'Applied',
  phone_screen: 'Phone Screen',
  early_interviews: 'Early Interviews',
  final_interviews: 'Final Interviews',
  offer: 'Offer',
  rejected_after_interview: 'Rejected After Interview',
  rejected_ignored: 'Rejected or Ignored',
  not_interested: 'Not Interested',
};
export const PLATFORM_LABELS: Record<Platform, string> = {
  workday: 'Workday',
  greenhouse: 'Greenhouse',
  ashby: 'Ashby',
  oracle: 'Oracle',
  successfactors: 'SuccessFactors',
  lever: 'Lever',
  icims: 'iCIMS',
  comeet: 'Comeet',
};
export const SENIORITY_LABELS: Record<SeniorityLevel, string> = {
  entry: 'Entry',
  mid: 'Mid',
  senior: 'Senior',
  lead: 'Lead',
  manager: 'Manager',
  director: 'Director',
  executive: 'Executive',
};
export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  queued: 'Queued',
  running: 'Running',
  stopping: 'Stopping',
  stopped: 'Stopped',
  finished: 'Finished',
  failed: 'Failed',
};
export const BOARD_STATUS_LABELS: Record<BoardStatus, string> = {
  succeeded: 'Succeeded',
  incomplete: 'Incomplete',
  failed: 'Failed',
};
