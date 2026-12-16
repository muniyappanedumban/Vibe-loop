/** Hide at once: two fingers tap three times within a second and a half. Pure (test/quickHide.test.ts). */
export const TAPS = 3, WITHIN = 1500;
/** times: when two fingers touched before. Gives the new list, and whether this was the last of the three. */
export function tap(times: number[], now: number): { times: number[]; hide: boolean } {
  const l = [...times.filter(t => now - t < WITHIN && now >= t), now]; return l.length >= TAPS ? { times: [], hide: true } : { times: l, hide: false };
}
