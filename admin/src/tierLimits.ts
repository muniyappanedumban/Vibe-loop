// R132: membership price limits. The server keeps paise and takes ₹10 to ₹1,00,000, the lowest first (routes_earn.py check_limits). Null = can't be sent.
export function paise(low: string, high: string): { tierMin: number; tierMax: number } | null {
  if (![low, high].every(x => /^\d{1,6}(\.\d{1,2})?$/.test(x.trim()))) return null;
  const [a, b] = [low, high].map(x => Math.round(Number(x) * 100));
  return a >= 1000 && a <= b && b <= 10_000_000 ? { tierMin: a, tierMax: b } : null;
}
