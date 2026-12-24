import { useCallback } from 'react';
import { useBeforeUnload } from 'react-router';

// Reloading or closing the tab never reaches the router.
export function useReloadWarning(isDirty: boolean) {
  useBeforeUnload(
    useCallback(
      (event) => {
        if (isDirty) event.preventDefault();
      },
      [isDirty],
    ),
  );
}
