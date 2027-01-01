import { useCallback, useEffect } from 'react';
import { useBlocker, type BlockerFunction } from 'react-router';
import { useReloadWarning } from '../../hooks/useReloadWarning';

// Sent with the navigation that closes a saved form, which still counts as changed at that moment.
export const SAVED_STATE = { isSaved: true };
const QUESTION = 'You have unsaved changes. Leave without saving?';

export function useUnsavedChangesWarning(isDirty: boolean) {
  const leavesDirtyPage = useCallback<BlockerFunction>(
    ({ nextLocation }) => isDirty && !nextLocation.state?.isSaved,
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
