import type { ReactNode } from 'react';
import type { SortDirection } from '../api/types';
import styles from './SortableHeader.module.css';

interface SortableHeaderProps<T extends string> {
  label: string;
  field: T;
  sort: T;
  direction: SortDirection;
  onSort: (field: T, direction: SortDirection) => void;
  children?: ReactNode;
}

export function SortableHeader<T extends string>({
  label,
  field,
  sort,
  direction,
  onSort,
  children,
}: SortableHeaderProps<T>) {
  const active = sort === field;
  const nextDirection = active && direction === 'asc' ? 'desc' : 'asc';
  return (
    <th
      scope="col"
      aria-sort={active ? (direction === 'asc' ? 'ascending' : 'descending') : 'none'}
      className={styles.header}
    >
      <button type="button" onClick={() => onSort(field, nextDirection)}>
        {label}
        <span aria-hidden="true">{active ? (direction === 'asc' ? ' ▲' : ' ▼') : ' ⇅'}</span>
      </button>
      {children}
    </th>
  );
}
