/** Small lists an admin keeps (busy hours, missions, circles on the map): the boxes of a row while somebody types, and what stands in the way of saving, in words. */
export type Col = { k: string; label: string; kind?: 'text' | 'number' | 'day' | 'yes' | 'choice'; choices?: [string, string][]; least?: number; most?: number; need?: boolean; whole?: boolean; width?: number; place?: string };
export type Typed = Record<string, string | boolean>;

const DAY = 86_400_000, IST = 19_800_000;
/** A day in India as people write it into a date box, and back: 0 or nothing stands for "no day". */
export const dayOf = (ms?: number | null): string => (ms ? new Date(ms + IST).toISOString().slice(0, 10) : '');
export const msOf = (day: string, end = false): number => { const t = Date.parse(`${day}T00:00:00Z`); return Number.isNaN(t) ? 0 : t - IST + (end ? DAY : 0); };

export const typed = (x: Record<string, unknown>, cols: Col[]): Typed => Object.fromEntries(cols.map(c => [c.k, c.kind === 'yes' ? !!x[c.k] : String(x[c.k] ?? '')]));
export const ready = (r: Typed, cols: Col[]): Record<string, unknown> => Object.fromEntries(cols.map(c => [c.k, c.kind === 'yes' ? !!r[c.k] : c.kind === 'number' ? Number(r[c.k]) : String(r[c.k] ?? '').trim()]));

const one = (r: Typed, c: Col): string => {
  if (c.kind === 'yes') return '';
  const s = String(r[c.k] ?? '').trim(); if (!s) return c.need === false ? '' : 'fill it in';
  if (c.kind === 'number') {
    const n = Number(s); if (!Number.isFinite(n)) return 'write a number'; if (c.whole !== false && !Number.isInteger(n)) return 'write a whole number';
    return c.least !== undefined && n < c.least ? `at least ${c.least}` : c.most !== undefined && n > c.most ? `at most ${c.most}` : '';
  }
  if (c.kind === 'day') return /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s)) ? '' : 'choose a day';
  if (c.kind === 'choice') return (c.choices ?? []).some(([v]) => v === s) ? '' : 'choose one';
  return c.least !== undefined && s.length < c.least ? `at least ${c.least} letters` : c.most !== undefined && s.length > c.most ? `at most ${c.most} letters` : '';
};
/** '' when every row can be saved; otherwise the first thing to put right. */
export function rowsProblem(rows: Typed[], cols: Col[], most = 100): string {
  if (rows.length > most) return `At most ${most} rows.`;
  for (let i = 0; i < rows.length; i++) for (const c of cols) { const p = one(rows[i], c); if (p) return `Row ${i + 1}, ${c.label.toLowerCase()}: ${p}.`; }
  return '';
}
/** Words between commas or on lines of their own, each once. */
export const list = (text: string): string[] => [...new Set(text.split(/[,\n]/).map(x => x.trim()).filter(Boolean))];
