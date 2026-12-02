// CSV for downloads (reports, leads). Pure; tested in test/csv.test.ts. A cell that a spreadsheet would run as a formula
// (=, +, -, @, tab, CR at the start) is prefixed with ' and quoted; quotes, commas and line breaks are quoted.
export function toCsv(rows: Record<string, unknown>[]) {
  const cols = [...new Set(rows.flatMap(r => Object.keys(r)))];
  const esc = (v: unknown) => { const s = v == null ? '' : String(v); return /[",\n\r]/.test(s) || /^[=+\-@\t\r]/.test(s) ? `"${s.replace(/^([=+\-@\t\r])/, "'$1").replace(/"/g, '""')}"` : s; };
  return [cols.join(','), ...rows.map(r => cols.map(c => esc(r[c])).join(','))].join('\n');
}
