import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useDeleteResume } from './useProfile';

export default function DeleteResume({ userId }: { userId: string }) {
  const remove = useDeleteResume(userId);
  return (
    <>
      <Button variant="danger" busy={remove.isPending} onClick={() => remove.mutate()}>
        Delete resume text
      </Button>
      <FormError error={remove.error} />
    </>
  );
}
