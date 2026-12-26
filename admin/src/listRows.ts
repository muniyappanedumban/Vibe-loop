// A list a person fills in as a small table. Pure rules only (tests: rowsForm.test.ts); the table itself is RowsForm.tsx.
// Money is typed in rupees and kept in paise, a rate is typed in percent and kept in hundredths of a percent, a date is the start of that day in India.
export type RowKind = 'text' | 'rupees' | 'percent' | 'number' | 'day' | 'date' | 'list' | 'yesno';
export type RowCol = { k: string; label: string; kind?: RowKind; choices?: [string, string][]; need?: boolean; max?: number; hint?: string };
export type Form = Record<string, string>;
const IST = 330 * 60_000;

export const toForm = (row: Record<string, unknown>, cols: RowCol[]): Form => Object.fromEntries(cols.map(c => {
  const v = row[c.k];
  if (c.kind === 'yesno') return [c.k, v ? 'yes' : ''];
  if (v === undefined || v === null || v === '') return [c.k, ''];
  if (c.kind === 'rupees' || c.kind === 'percent') return [c.k, String(Number(v) / 100)];
  if (c.kind === 'date') return [c.k, new Date(Number(v) + IST).toISOString().slice(0, 10)];
  if (c.kind === 'list') return [c.k, (v as string[]).join(', ')];
  return [c.k, String(v)];
}));

/** The typed line as the server wants it, or a plain sentence that says what to correct. */
export function fromForm(f: Form, cols: RowCol[], n: number): { row: Record<string, unknown> } | { problem: string } {
  const row: Record<string, unknown> = {};
  for (const c of cols) {
    const t = (f[c.k] ?? '').trim(), at = `Line ${n}, ${c.label}`;
    if (c.kind === 'yesno') { row[c.k] = t === 'yes'; continue; }
    if (!t) { if (c.need) return { problem: `${at}: fill this in.` }; if (c.kind === 'list') row[c.k] = []; else if (!c.kind || c.kind === 'text') row[c.k] = ''; else row[c.k] = null; continue; }
    if (c.kind === 'rupees' || c.kind === 'percent' || c.kind === 'number') {
      const x = Number(t.replace(/[₹,%\s]/g, '')); if (!Number.isFinite(x) || x < 0) return { problem: `${at}: type a number.` };
      if (c.max !== undefined && x > c.max) return { problem: `${at}: at most ${c.max}.` };
      row[c.k] = c.kind === 'number' ? x : Math.round(x * 100);
    } else if (c.kind === 'day' || c.kind === 'date') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(t) || Number.isNaN(Date.parse(t))) return { problem: `${at}: choose a date.` };
      row[c.k] = c.kind === 'day' ? t : Date.parse(t) - IST;
    } else if (c.kind === 'list') row[c.k] = t.split(',').map(x => x.trim()).filter(Boolean);
    else row[c.k] = t;
  }
  return { row };
}

/** All lines. An empty line is left out, not refused. `was` = which line of the old list it was, for what the table does not show (an id). */
export function readRows(forms: Form[], cols: RowCol[]): { rows: Record<string, unknown>[] } | { problem: string } {
  const rows: Record<string, unknown>[] = [];
  for (const [i, f] of forms.entries()) {
    if (cols.every(c => c.kind === 'yesno' || !(f[c.k] ?? '').trim())) continue;
    const r = fromForm(f, cols, i + 1); if ('problem' in r) return r; rows.push(f['#'] ? { ...r.row, was: Number(f['#']) } : r.row);
  }
  return { rows };
}
