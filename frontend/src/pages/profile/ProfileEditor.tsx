import type { Preset, Profile, User } from '../../api/types';
import { Button } from '../../components/Button';
import { FormError } from '../../components/FormError';
import { useDistanceForm } from '../../components/useDistanceForm';
import MoreDetails from './MoreDetails';
import PlacePaySection from './PlacePaySection';
import PresetNotice from './PresetNotice';
import PresetPicker from './PresetPicker';
import ResumeFill from './ResumeFill';
import TargetSection from './TargetSection';
import { useDraftProfile } from './useProfile';
import { useProfileEditor } from './useProfileEditor';
import { useUnsavedChangesWarning } from './useUnsavedChangesWarning';
import styles from './ProfileDialog.module.css';

interface ProfileEditorProps {
  user: User;
  profile: Profile;
  presets: readonly Preset[];
  onSaved: (startsScoring: boolean) => void;
  onCancel: () => void;
}

export default function ProfileEditor({
  user,
  profile,
  presets,
  onSaved,
  onCancel,
}: ProfileEditorProps) {
  const distance = useDistanceForm();
  const editor = useProfileEditor({ user, profile, presets, distance, onSaved });
  const draft = useDraftProfile(user.id, editor.applyDraft);
  const { values, setField, save } = editor;
  useUnsavedChangesWarning(editor.isDirty);
  return (
    <form
      className={styles.form}
      onSubmit={(event) => {
        event.preventDefault();
        editor.submit();
      }}
    >
      <p className={styles.intro}>
        {profile.confirmed_at
          ? 'Changes apply to new jobs. Use Re-score My Jobs for the ones you have.'
          : 'We use this to find and score jobs for you. You can change it any time in Account Settings.'}
      </p>
      <div className={styles.columns}>
        <fieldset className={styles.start} disabled={save.isPending}>
          <ResumeFill
            userId={user.id}
            hasResume={profile.has_resume}
            filled={editor.filled}
            draft={draft}
          />
          <PresetPicker
            presets={presets}
            chosenId={editor.presetId}
            onChoose={editor.choosePreset}
          />
        </fieldset>
        <fieldset className={styles.fields} disabled={save.isPending}>
          <PresetNotice preset={editor.preset} isSwitching={editor.isSwitching} />
          <fieldset className={styles.fields} disabled={editor.isSwitching}>
            <TargetSection values={values} setField={setField} />
          </fieldset>
          <PlacePaySection
            values={values}
            setField={setField}
            distance={distance}
            isPayLocked={editor.isSwitching}
          />
          <MoreDetails values={values} setField={setField} isLocked={editor.isSwitching} />
        </fieldset>
      </div>
      <footer className={styles.footer}>
        <span>
          <em>*</em> One title or one title word is required
        </span>
        <FormError error={save.error ?? distance.profile.error} />
        <Button variant="secondary" onClick={onCancel}>
          {profile.confirmed_at ? 'Cancel' : 'Finish Later'}
        </Button>
        <Button type="submit" busy={save.isPending} disabled={draft.isPending}>
          {profile.confirmed_at ? 'Save Changes' : 'Save and Find Jobs'}
        </Button>
      </footer>
    </form>
  );
}
