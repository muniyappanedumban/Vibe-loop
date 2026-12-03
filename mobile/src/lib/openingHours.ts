// R153: opening hours as a person types them ("9-18", "9:30 - 18:00", empty = closed). Pure, so it can be tested.
export type Day = { open: string; close: string } | null;
const one = (v: string) => { const m = /^(\d{1,2})(?:[:.](\d{2}))?$/.exec(v.trim()); if (!m || +m[1] > 23 || +(m[2] ?? 0) > 59) return null; return `${m[1].padStart(2, '0')}:${m[2] ?? '00'}`; };
/** null = closed; undefined = not a time. */
export function readDay(v: string): Day | undefined {
  if (!v.trim()) return null;
  const p = v.split(/[-–—]/); const open = p.length === 2 ? one(p[0]) : null; const close = p.length === 2 ? one(p[1]) : null;
  return open && close && open !== close ? { open, close } : undefined;
}
export const showDay = (d: Day | undefined) => (d ? `${d.open}-${d.close}` : '');
