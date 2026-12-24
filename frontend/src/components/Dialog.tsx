import { useEffect, useId, useRef, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { Button } from './Button';
import styles from './Dialog.module.css';

export interface DialogProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  className?: string;
}

export function Dialog({ open, title, onClose, children, className = '' }: DialogProps) {
  const titleId = useId();
  const panel = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  }, [onClose]);
  useEffect(() => {
    if (!open || !panel.current) return;
    return activateDialog(panel.current, () => close.current());
  }, [open]);
  if (!open) return null;
  return createPortal(
    <div className={styles.backdrop}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={`${styles.dialog} ${className}`}
      >
        <header className={styles.header}>
          <h2 id={titleId}>{title}</h2>
          <Button variant="secondary" onClick={onClose} aria-label="Close">
            Close
          </Button>
        </header>
        <div className={styles.body}>{children}</div>
      </div>
    </div>,
    document.body,
  );
}

function activateDialog(panel: HTMLDivElement, onClose: () => void): () => void {
  const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const bodyOverflow = document.body.style.overflow;
  const siblings = makeBackgroundInert(panel.parentElement);
  document.body.style.overflow = 'hidden';
  (findFocusable(panel)[0] ?? panel).focus();
  const onKeyDown = (event: KeyboardEvent) => containKeyboard(event, panel, onClose);
  const onFocus = (event: FocusEvent) => {
    if (event.target instanceof Node && !panel.contains(event.target))
      (findFocusable(panel)[0] ?? panel).focus();
  };
  document.addEventListener('keydown', onKeyDown);
  document.addEventListener('focusin', onFocus);
  return () => {
    document.removeEventListener('keydown', onKeyDown);
    document.removeEventListener('focusin', onFocus);
    document.body.style.overflow = bodyOverflow;
    for (const [element, wasInert] of siblings) element.inert = wasInert;
    if (opener?.isConnected) opener.focus();
  };
}

function makeBackgroundInert(backdrop: HTMLElement | null): Map<HTMLElement, boolean> {
  const siblings = new Map<HTMLElement, boolean>();
  for (const child of document.body.children) {
    if (!(child instanceof HTMLElement) || child === backdrop) continue;
    siblings.set(child, child.inert);
    child.inert = true;
  }
  return siblings;
}

function containKeyboard(event: KeyboardEvent, panel: HTMLElement, onClose: () => void) {
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation();
    onClose();
    return;
  }
  if (event.key !== 'Tab') return;
  const items = findFocusable(panel);
  const first = items[0] ?? panel;
  const last = items[items.length - 1] ?? panel;
  if (event.shiftKey && (document.activeElement === first || document.activeElement === panel)) {
    event.preventDefault();
    last.focus();
  } else if (
    !event.shiftKey &&
    (document.activeElement === last || document.activeElement === panel)
  ) {
    event.preventDefault();
    first.focus();
  }
}

function findFocusable(panel: HTMLElement): HTMLElement[] {
  const elements = panel.querySelectorAll<HTMLElement>(
    'a[href], button, input, select, textarea, [tabindex]',
  );
  const focusable: HTMLElement[] = [];
  for (const element of elements) {
    if (
      element.tabIndex < 0 ||
      element.matches(':disabled') ||
      element.closest('[hidden], [inert]')
    )
      continue;
    const style = getComputedStyle(element);
    if (style.display === 'none' || style.visibility === 'hidden') continue;
    focusable.push(element);
  }
  return focusable;
}
