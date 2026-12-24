const DAY_MS = 24 * 60 * 60 * 1000;
const relativeFormat = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

export function RelativeDate({ value }: { value: string }) {
  const date = new Date(value);
  const days = Math.max(0, Math.floor((Date.now() - date.getTime()) / DAY_MS));
  return (
    <time dateTime={value} title={date.toLocaleDateString('en', { dateStyle: 'long' })}>
      {relativeFormat.format(-days, 'day')}
    </time>
  );
}
