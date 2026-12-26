// UX 51: an import shows what it will do before anything is sent: which column is which, the rows it can't use and keys given twice.
// Pure; test/uxLane5.test.ts. The rows that pass go to the server as a plain key,text file (csvParts cuts a big one in pieces).
export const MAX_FILE = 10 * 1024 * 1024;      // this page takes files up to 10 MB; the server gets them in parts
export const sizeText = (n: number) => (n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

/** Rows of a CSV (quotes, "" inside quotes, line breaks inside quotes, a BOM, CRLF). */
export function parseCsv(text: string): string[][] {
  const out: string[][] = []; let row: string[] = [], cell = '', q = false; const t = text.replace(/^\uFEFF/, '');
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (q) { if (c === '"' && t[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; continue; }
    if (c === '"') q = true; else if (c === ',') { row.push(cell); cell = ''; } else if (c === '\n' || c === '\r') { if (c === '\r' && t[i + 1] === '\n') i++; row.push(cell); out.push(row); row = []; cell = ''; } else cell += c;
  }
  if (cell || row.length) { row.push(cell); out.push(row); }
  return out.filter(r => r.some(x => x.trim()));
}
/** Which column holds the key and which the words, from the first row's names ("key", "text"; else the last column). */
export function guessColumns(head: string[]): { key: number; text: number; hasHead: boolean } {
  const h = head.map(x => x.trim().toLowerCase()); const key = h.indexOf('key'); const text = h.findIndex(x => ['text', 'translation', 'value'].includes(x));
  if (key >= 0) return { key, text: text >= 0 ? text : h.length - 1, hasHead: true };
  return { key: 0, text: Math.max(1, head.length - 1), hasHead: false };
}
export type Preview = { good: [string, string][]; bad: { line: number; why: string }[]; twice: string[]; blank: number };
/** What the import would do with this column choice. Empty words leave a string as it is (the server's rule), so they are counted, not sent. */
export function preview(rows: string[][], key: number, text: number, hasHead: boolean): Preview {
  const good: [string, string][] = [], bad: Preview['bad'] = [], seen = new Map<string, number>(); let blank = 0;
  rows.forEach((r, i) => {
    if (hasHead && i === 0) return; const line = i + 1; const k = (r[key] ?? '').trim(); const v = r[text] ?? '';
    if (!k) { bad.push({ line, why: 'No key' }); return; }
    if (!/^[A-Za-z0-9_.-]{1,120}$/.test(k)) { bad.push({ line, why: `“${k.slice(0, 40)}” is not a key (letters, digits, . _ - only, at most 120)` }); return; }      // the server's own rule (i18n_admin.KEY)
    if (r.length <= Math.max(key, text)) { bad.push({ line, why: 'Fewer columns than the others' }); return; }
    if (!v.trim()) { blank++; return; }
    seen.set(k, (seen.get(k) ?? 0) + 1); good.push([k, v]);
  });
  return { good, bad, twice: [...seen].filter(([, n]) => n > 1).map(([k]) => k), blank };
}
/** The rows that pass, as the plain file the server reads. For a key given twice the last one counts, as the server would. */
export function toCsv(good: [string, string][]): string {
  const last = new Map(good); const q = (s: string) => `"${s.replace(/"/g, '""')}"`;
  return ['key,text', ...[...last].map(([k, v]) => `${q(k)},${q(v)}`)].join('\n');
}
