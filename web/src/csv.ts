// CSV for downloads (reports, leads). Pure; tested in test/csv.test.ts. A cell that a spreadsheet would run as a formula
// (=, +, -, @, tab, CR at the start) is prefixed with ' and quoted; quotes, commas and line breaks are quoted.
/** The formula-defusing rule shared by the CSV and Excel exports (R114): a leading = + - @ tab CR gets a ' in front. */
export const defuse = (s: string) => s.replace(/^([=+\-@\t\r])/, "'$1");
export function toCsv(rows: Record<string, unknown>[]) {
  const cols = [...new Set(rows.flatMap(r => Object.keys(r)))];
  const esc = (v: unknown) => { const s = v == null ? '' : String(v); return /[",\n\r]/.test(s) || /^[=+\-@\t\r]/.test(s) ? `"${defuse(s).replace(/"/g, '""')}"` : s; };
  return [cols.join(','), ...rows.map(r => cols.map(c => esc(r[c])).join(','))].join('\n');
}
/** Campaign "By day" export rows (CSV, Excel, PDF share them): spend in rupees with 2 decimals, the paise column left out. */
export const dailyRows = (byDay: { spend: number }[]) => byDay.map(r => ({ ...r, spend_inr: (r.spend / 100).toFixed(2), spend: undefined }));
