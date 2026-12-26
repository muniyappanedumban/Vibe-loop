// UX 55: every dashboard card says how old its numbers are. Pure; test/uxLane5.test.ts.
export function freshText(at: number | null | undefined, now: number): string {
  if (!at) return 'Loading…';
  const m = Math.floor((now - at) / 60_000);
  return m < 1 ? 'Updated just now' : m < 60 ? `Updated ${m} min ago` : `Updated ${Math.floor(m / 60)} h ago`;
}
