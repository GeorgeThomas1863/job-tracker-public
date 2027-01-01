import { useEffect, useRef, useState } from 'react';
import type { JobListItem } from '../../api/types';
import { FormError } from '../../components/FormError';
import { useJobDraft, type JobDraft } from './useJobDraft';
import { useSaveBeforeLeaving } from './useSaveBeforeLeaving';
import styles from './jobs.module.css';

export function NotesCell({ job }: { job: JobListItem }) {
  const [isEditing, setEditing] = useState(false);
  const [isGuarded, setGuarded] = useState(false);
  const notes = useJobDraft(job.id, job.notes, (text) => ({ notes: text }));
  const label = `Notes for ${job.title}`;
  useSaveOnRemoval(notes);

  function change(text: string) {
    setGuarded(true);
    notes.setText(text);
  }

  function stopEditing() {
    setEditing(false);
    notes.save();
  }

  return (
    <>
      {isGuarded && <LeavingGuard notes={notes} onSettled={() => setGuarded(false)} />}
      {isEditing ? (
        <textarea
          autoFocus
          rows={3}
          aria-label={label}
          value={notes.text}
          onChange={(event) => change(event.target.value)}
          onBlur={stopEditing}
        />
      ) : (
        <button
          type="button"
          className={styles.notesButton}
          aria-label={label}
          title={notes.text || undefined}
          onClick={() => setEditing(true)}
        >
          {notes.text || '—'}
        </button>
      )}
      <FormError error={notes.saveFailed ? `Not saved: ${notes.error?.message}` : null} />
    </>
  );
}

// A refresh of the list can take the row away while its note is being typed.
function useSaveOnRemoval(notes: JobDraft) {
  const latest = useRef(notes);
  useEffect(() => {
    latest.current = notes;
  });
  useEffect(
    () => () => {
      const { isSaving, saveFailed, save } = latest.current;
      if (!isSaving && !saveFailed) save();
    },
    [],
  );
}

interface LeavingGuardProps {
  notes: JobDraft;
  onSettled: () => void;
}

// Mounted only when needed, because the router allows one blocker and every row has notes.
// It stays after the save until the navigation that waited for it has gone through.
function LeavingGuard({ notes, onSettled }: LeavingGuardProps) {
  const blockerState = useSaveBeforeLeaving([notes]);
  const isSettled = !notes.isUnsaved && blockerState === 'unblocked';
  useEffect(() => {
    if (isSettled) onSettled();
  });
  return null;
}
