import type { CategoryPoints } from '../../api/types';
import { SCORE_CATEGORIES } from './jobDisplay';
import styles from './jobs.module.css';

export function ScoreBars({ points }: { points: CategoryPoints }) {
  return (
    <dl className={styles.bars}>
      {SCORE_CATEGORIES.map(({ field, label, maximum }) => (
        <div key={field}>
          <dt>{label}</dt>
          <dd>
            <svg className={styles.bar} aria-hidden="true">
              <rect width={`${((points[field] ?? 0) / maximum) * 100}%`} height="100%" />
            </svg>
            <span>{points[field] === null ? 'Unknown' : `${points[field]} of ${maximum}`}</span>
          </dd>
        </div>
      ))}
    </dl>
  );
}
