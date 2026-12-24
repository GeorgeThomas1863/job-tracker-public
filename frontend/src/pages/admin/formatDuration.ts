export function formatDuration(milliseconds: number): string {
  return `${(milliseconds / 1000).toFixed(1)} seconds`;
}
