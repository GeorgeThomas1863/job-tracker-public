import { Link } from 'react-router';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { useJobSummary } from './useJobs';

export function JobsNotice() {
  const { data: summary, error } = useJobSummary();
  if (error) return <FormError error={error} />;
  if (!summary) return null;
  if (summary.limit_reached) {
    return (
      <Notice tone="warning">Today's AI limit is reached. Jobs waiting: {summary.waiting}.</Notice>
    );
  }
  if (summary.is_matching)
    return <Notice>Scoring your jobs. Jobs waiting: {summary.waiting}.</Notice>;
  if (summary.total_scored === 0) {
    return (
      <Notice>
        Nothing found yet. <Link to="/profile">Review your profile</Link>.
      </Notice>
    );
  }
  return null;
}
