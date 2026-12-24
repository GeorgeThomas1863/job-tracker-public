import { Link, useParams } from 'react-router';
import { FormError } from '../../components/FormError';
import { Spinner } from '../../components/Spinner';
import { RunBoards } from './RunBoards';
import { RunProgress } from './RunProgress';
import { useRunDetail } from './useRuns';

export default function RunDetailPage() {
  const { id = '' } = useParams();
  const { data, error, isPending } = useRunDetail(id);
  return (
    <section>
      <Link to="/admin/runs">All runs</Link>
      <h1>Run details</h1>
      <FormError error={error} />
      {isPending && <Spinner />}
      {data && (
        <>
          <RunProgress run={data.run} />
          <RunBoards boards={data.boards} />
        </>
      )}
    </section>
  );
}
