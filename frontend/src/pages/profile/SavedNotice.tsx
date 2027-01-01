import { Link } from 'react-router';
import { Notice } from '../../components/Notice';

export default function SavedNotice() {
  return (
    <Notice tone="success">
      Profile saved. <Link to="/jobs">View jobs</Link>
    </Notice>
  );
}
