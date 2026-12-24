import { useCallback, useEffect } from 'react';
import { useBlocker, type BlockerFunction } from 'react-router';
import { useReloadWarning } from '../../hooks/useReloadWarning';

const QUESTION = 'You have unsaved changes. Leave without saving?';

export function useUnsavedChangesWarning(isDirty: boolean) {
  const leavesDirtyPage = useCallback<BlockerFunction>(
    ({ currentLocation, nextLocation }) =>
      isDirty && currentLocation.pathname !== nextLocation.pathname,
    [isDirty],
  );
  const blocker = useBlocker(leavesDirtyPage);
  useEffect(() => {
    if (blocker.state !== 'blocked') return;
    if (window.confirm(QUESTION)) blocker.proceed();
    else blocker.reset();
  }, [blocker]);
  useReloadWarning(isDirty);
}
