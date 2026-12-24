import type { Page } from '../api/types';
import { Button } from './Button';
import styles from './Pagination.module.css';

export function Pagination({
  data,
  onPageChange,
}: {
  data: Page<unknown>;
  onPageChange: (page: number) => void;
}) {
  const { page, total, page_size } = data;
  const pages = Math.max(1, Math.ceil(total / page_size));
  return (
    <nav aria-label="Pagination" className={styles.pagination}>
      <Button variant="secondary" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
        Previous
      </Button>
      <span aria-live="polite">
        Page {page} of {pages} · {total} results
      </span>
      <Button variant="secondary" disabled={page >= pages} onClick={() => onPageChange(page + 1)}>
        Next
      </Button>
    </nav>
  );
}
