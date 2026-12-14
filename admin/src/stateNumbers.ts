/** A state's own emergency numbers, as typed in admin > Places and travel. Same rules as the server (travel.py NumberIn, at most 12). */
export type Num = { n: string; name: string };
export const MOST = 12;
/** What is wrong with the list, in plain words, or null when it may be saved. An empty list is fine: it removes the state's numbers. */
export function numbersProblem(rows: Num[]): string | null {
  if (rows.length > MOST) return `At most ${MOST} numbers for one state.`;
  const seen = new Set<string>();
  for (const [i, r] of rows.entries()) {
    const n = r.n.trim(), name = r.name.trim();
    if (!/^\d{3,11}$/.test(n)) return `Number ${i + 1}: 3 to 11 digits, no spaces or +.`;
    if (name.length < 2 || name.length > 40) return `Number ${i + 1}: say who answers, 2 to 40 letters.`;
    if (seen.has(n)) return `${n} is in the list twice.`;
    seen.add(n);
  }
  return null;
}
