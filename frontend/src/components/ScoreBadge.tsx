import { MAX_SCORE } from '../api/types';
import { readScoreStrength } from './scoreStrength';
import styles from './ScoreBadge.module.css';

interface ScoreBadgeProps {
  score: number | null;
}

export function ScoreBadge({ score }: ScoreBadgeProps) {
  return (
    <span
      className={`${styles.score} ${styles[readScoreStrength(score)]}`}
      aria-label={score === null ? 'Not scored' : `Score ${score} out of ${MAX_SCORE}`}
    >
      {score ?? '—'}
    </span>
  );
}
