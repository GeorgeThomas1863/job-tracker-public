export function FlagList({ title, flags }: { title: string; flags: string[] }) {
  if (flags.length === 0) return null;
  return (
    <>
      <h3>{title}</h3>
      <ul>
        {flags.map((flag) => (
          <li key={flag}>{flag}</li>
        ))}
      </ul>
    </>
  );
}
