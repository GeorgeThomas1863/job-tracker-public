import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { Notice } from '../../components/Notice';
import { useRescore } from './useProfile';
import styles from './ProfilePage.module.css';

export default function RescoreAction() {
  const rescore = useRescore();
  return (
    <section className={styles.apart}>
      <p>
        Scores your open matches again using the saved profile. This counts against your daily AI
        limit.
      </p>
      <Button variant="secondary" busy={rescore.isPending} onClick={() => rescore.mutate()}>
        Re-score my jobs
      </Button>
      {rescore.data && (
        <Notice tone="success">Jobs queued for re-scoring: {rescore.data.queued}</Notice>
      )}
      <FormError error={rescore.error} />
    </section>
  );
}
