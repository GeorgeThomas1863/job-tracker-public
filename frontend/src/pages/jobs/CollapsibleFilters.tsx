import { useId, useState, type ReactNode } from 'react';
import { Button } from '../../components/Button';
import styles from './controls.module.css';

interface CollapsibleFiltersProps {
  activeCount: number;
  children: ReactNode;
}

// Only phones show the button. Wider screens always show the filters.
export function CollapsibleFilters({ activeCount, children }: CollapsibleFiltersProps) {
  const [isOpen, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <div className={styles.filterToggle}>
        <Button
          variant="secondary"
          aria-expanded={isOpen}
          aria-controls={id}
          onClick={() => setOpen(!isOpen)}
        >
          {activeCount ? `Filters (${activeCount} active)` : 'Filters'}
        </Button>
      </div>
      <div id={id} className={isOpen ? undefined : styles.collapsed}>
        {children}
      </div>
    </>
  );
}
