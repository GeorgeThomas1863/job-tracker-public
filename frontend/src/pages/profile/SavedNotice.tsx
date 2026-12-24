import { Link } from 'react-router';
import { Notice } from '../../components/Notice';

export default function SavedNotice({ isVerified }: { isVerified: boolean }) {
  return (
    <Notice tone="success">
      {isVerified
        ? 'Profile saved. '
        : 'Profile saved. Matching starts after you verify your email. '}
      <Link to="/jobs">View jobs</Link>
    </Notice>
  );
}
