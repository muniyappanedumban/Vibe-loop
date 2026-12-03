export type GhostAt = { start: number; end: number; tz?: number };
export const GHOST_AT: GhostAt = { start: 22, end: 7 };
/** An hour earlier or later; never the same hour as the other end (that would be no time at all). */
export function nextHour(a: GhostAt, k: 'start' | 'end', by: 1 | -1): GhostAt {
  const other = a[k === 'start' ? 'end' : 'start']; let h = (a[k] + by + 24) % 24; if (h === other) h = (h + by + 24) % 24;
  return { ...a, [k]: h };
}
export const clockHour = (h: number) => `${h % 12 || 12}:00 ${h < 12 ? 'AM' : 'PM'}`;
