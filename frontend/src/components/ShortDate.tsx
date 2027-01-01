// Day first, as in job-finder: 8 Dec 2026.
const format = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
});

export function ShortDate({ value }: { value: string }) {
  return <time dateTime={value}>{format.format(new Date(value))}</time>;
}
