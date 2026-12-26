// The area screens (features.areaScreens, OFF): My Day as rings, jobs one card at a time. Pure (tested).
/** A soft mark for each ring, no medical target. */
export const MARKS = { steps: 6000, minutes: 30, water: 8, meals: 3 } as const;
export type RingKey = keyof typeof MARKS;
export type Ring = { key: RingKey; have: number; mark: number; part: number };
/** One ring for each thing this person may note; a value that can't be read counts as nothing. */
export const ringsOf = (t: Partial<Record<RingKey, number>>, open: readonly RingKey[]): Ring[] => (Object.keys(MARKS) as RingKey[]).filter(k => open.includes(k)).map(key => {
  const v = t[key], have = typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : 0; return { key, have, mark: MARKS[key], part: Math.min(1, have / MARKS[key]) }; });
/** All rings together, 0 to 100. */
export const wholeOf = (r: Ring[]): number => (r.length ? Math.round((r.reduce((a, x) => a + x.part, 0) / r.length) * 100) : 0);
/** Which card is on top: the first one not put aside. */
export const topOf = <J extends { id: string }>(rows: readonly J[], aside: readonly string[]): { top: J | null; next: J | null; left: number } => { const l = rows.filter(j => !aside.includes(j.id)); return { top: l[0] ?? null, next: l[1] ?? null, left: l.length }; };
/** A drag far enough to the side is an answer; less goes back. */
export const swipeOf = (dx: number): 'open' | 'aside' | null => (dx > 110 ? 'open' : dx < -110 ? 'aside' : null);
