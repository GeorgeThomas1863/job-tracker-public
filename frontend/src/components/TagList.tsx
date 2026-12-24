import styles from './TagList.module.css';

export function TagList({
  label,
  words,
  onChange,
}: {
  label: string;
  words: readonly string[];
  onChange: (words: string[]) => void;
}) {
  function removeWord(index: number) {
    const next = [...words];
    next.splice(index, 1);
    onChange(next);
  }
  return (
    <ul className={styles.tags} aria-label={`${label} words`}>
      {words.map((word, index) => (
        <li key={word}>
          {word}
          <button type="button" aria-label={`Remove ${word}`} onClick={() => removeWord(index)}>
            ×
          </button>
        </li>
      ))}
    </ul>
  );
}
