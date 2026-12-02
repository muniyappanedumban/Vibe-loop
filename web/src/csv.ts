// CSV for downloads (reports, leads). Pure; tested in test/csv.test.ts. A cell that a spreadsheet would run as a formula
// (=, +, -, @, tab, CR at the start) is prefixed with ' and quoted; quotes, commas and line breaks are quoted.
/** The formula-defusing rule shared by the CSV and Excel exports (R114): a leading = + - @ tab CR gets a ' in front. */
/** Spreadsheets also run a formula after leading spaces and from full-width signs (＝＋－＠): those count too (vibeloop5 NIT). */
const FORMULA = /^[\s]*[=+\-@\t\r\uFF1D\uFF0B\uFF0D\uFF20]/;
export const looksLikeFormula = (s: string) => FORMULA.test(s);
export const defuse = (s: string) => (looksLikeFormula(s) ? "'" + s : s);
export function toCsv(rows: Record<string, unknown>[]) {
  const cols = [...new Set(rows.flatMap(r => Object.keys(r)))];
  const esc = (v: unknown) => { const s = v == null ? '' : String(v); return /[",\n\r]/.test(s) || looksLikeFormula(s) ? `"${defuse(s).replace(/"/g, '""')}"` : s; };
  return [cols.join(','), ...rows.map(r => cols.map(c => esc(r[c])).join(','))].join('\n');
}
/** Campaign "By day" export rows (CSV, Excel, PDF share them): spend in rupees with 2 decimals, the paise column left out. */
export const dailyRows = (byDay: { spend: number }[]) => byDay.map(r => ({ ...r, spend_inr: (r.spend / 100).toFixed(2), spend: undefined }));

/** One lead as an export row: our columns first; a form field whose name clashes with one of them (e.g. "id", "stage") is kept as
 *  "form_<name>" instead of overwriting it (vibeloop5 NIT). Other field names are unchanged. */
export function leadRow(fixed: Record<string, unknown>, fields: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = { ...fixed };
  for (const [k, v] of Object.entries(fields)) { let key = k in out ? `form_${k}` : k; while (key in out) key = `form_${key}`; out[key] = v; }
  return out;
}
