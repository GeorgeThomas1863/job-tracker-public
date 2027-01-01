const AMOUNT = '([0-9][0-9,]*(?:\\.[0-9]+)?)\\s*([km])?(?![a-z0-9])(?:\\s*/\\s*year)?';
const RANGE = new RegExp(`${AMOUNT}[^0-9a-z]*(?:-|–|—|to)[^0-9a-z]*${AMOUNT}`, 'i');
const OTHER_CURRENCY = /€|£|CA\$|A\$|\b(?:CAD|EUR|GBP|AUD|INR|JPY|PLN|CHF|SGD)\b/;
const HOURLY = /\bhour|\/\s*hr\b/i;
const MULTIPLIERS: Record<string, number> = { k: 1_000, m: 1_000_000 };
const SMALLEST_YEARLY_PAY = 1_000;

// Job boards wrap the range in long sentences. Anything that is not a clear dollar range stays as written.
export function formatSalary(text: string): string {
  const range = RANGE.exec(text);
  if (!range || OTHER_CURRENCY.test(text)) return text;
  const [, low = '', lowSuffix, high = '', highSuffix] = range;
  // In "90 - 120k" the suffix belongs to both amounts.
  const amounts = [readAmount(low, lowSuffix ?? highSuffix), readAmount(high, highSuffix)];
  const isYearly = Math.min(...amounts) >= SMALLEST_YEARLY_PAY;
  if (!isYearly && !HOURLY.test(text)) return text;
  const [from, to] = amounts.map(isYearly ? formatThousands : formatDollars);
  return isYearly ? `${from} – ${to}` : `${from} – ${to} / hr`;
}

function readAmount(digits: string, suffix: string | undefined): number {
  return Number(digits.replaceAll(',', '')) * (MULTIPLIERS[suffix?.toLowerCase() ?? ''] ?? 1);
}

function formatThousands(amount: number): string {
  return `$${Math.round(amount / 1_000)}K`;
}

function formatDollars(amount: number): string {
  return `$${Math.round(amount)}`;
}
