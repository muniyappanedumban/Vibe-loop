// Many rows from a file (owner list, 27 Dec: import with a sample, a look first and a file of what failed): reads a CSV or an Excel file into rows and says which can't be used.
// Nothing is sent from here. Pure; test/tableFile.test.ts.
import { MAX_FILE, parseCsv } from './csvImport';

export type Col = { key: string; name: string; /** a row without it can't be used */ must?: boolean; /** for the sample file */ like: string; /** what is wrong with a value that is there */ bad?: (v: string) => string | null };
export type Line = { id: string; line: number; v: Record<string, string> };
export type Plan = { good: Line[]; bad: { line: number; why: string }[]; missing: string[]; unknown: string[] };
const MOST_INSIDE = 40 * 1024 * 1024;      // an Excel file is packed: this is the most it may hold

const u = (b: Uint8Array, at: number, n: 2 | 4) => { let x = 0; for (let i = n - 1; i >= 0; i--) x = x * 256 + (b[at + i] ?? 0); return x; };
async function unpack(b: Uint8Array): Promise<string> {
  const r = new Blob([b as BlobPart]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader(), parts: Uint8Array[] = []; let n = 0;
  for (;;) { const { done, value } = await r.read(); if (done) break; n += value.length; if (n > MOST_INSIDE) { await r.cancel(); throw new Error('This file holds too much. Split it.'); } parts.push(value); }
  return new Blob(parts as BlobPart[]).text();
}
async function inside(b: Uint8Array, want: (name: string) => boolean): Promise<Record<string, string>> {
  let end = b.length - 22; while (end >= 0 && u(b, end, 4) !== 0x06054b50) end--; if (end < 0) throw new Error('This is not an Excel file (.xlsx)');
  const out: Record<string, string> = {}; let at = u(b, end + 16, 4);
  for (let i = u(b, end + 10, 2); i > 0 && u(b, at, 4) === 0x02014b50; i--) {
    const how = u(b, at + 10, 2), size = u(b, at + 20, 4), n = u(b, at + 28, 2), head = u(b, at + 42, 4), name = new TextDecoder().decode(b.subarray(at + 46, at + 46 + n));
    if (want(name)) { const from = head + 30 + u(b, head + 26, 2) + u(b, head + 28, 2), raw = b.subarray(from, from + size); out[name] = how ? await unpack(raw) : new TextDecoder().decode(raw); }
    at += 46 + n + u(b, at + 30, 2) + u(b, at + 32, 2);
  }
  return out;
}
const plain = (x: string) => x.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&#(x?)([0-9a-f]+);/gi, (_, h, d) => String.fromCodePoint(parseInt(d, h ? 16 : 10))).replace(/&amp;/g, '&');
const words = (x: string) => plain([...x.replace(/<rPh[\s\S]*?<\/rPh>/g, '').matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map(m => m[1]).join(''));
const colNo = (ref: string) => [...ref.replace(/\d+/g, '')].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1;
/** The first sheet of an Excel file, as rows of texts. */
export async function readExcel(b: Uint8Array): Promise<string[][]> {
  const f = await inside(b, n => n === 'xl/sharedStrings.xml' || /^xl\/worksheets\/[^/]+\.xml$/.test(n)), sheet = Object.keys(f).filter(n => n.startsWith('xl/worksheets/')).sort((x, y) => x.length - y.length || x.localeCompare(y))[0];
  if (!sheet) throw new Error('There is no sheet in this file');
  const shared = [...(f['xl/sharedStrings.xml'] ?? '').matchAll(/<si>([\s\S]*?)<\/si>|<si\/>/g)].map(m => words(m[1] ?? '')), out: string[][] = [];
  for (const [, inner] of f[sheet].matchAll(/<row(?:\s[^>]*)?>([\s\S]*?)<\/row>/g)) {
    const row: string[] = [];
    for (const [, at, body] of inner.matchAll(/<c((?:\s[^>]*?)?)(?:\/>|>([\s\S]*?)<\/c>)/g)) {
      const ref = /\sr="([A-Z]+)\d+"/.exec(at)?.[1], kind = /\st="(\w+)"/.exec(at)?.[1], v = plain(/<v>([\s\S]*?)<\/v>/.exec(body ?? '')?.[1] ?? ''), i = ref ? colNo(ref) : row.length; if (i > 200) continue;
      while (row.length < i) row.push(''); row[i] = kind === 's' ? shared[Number(v)] ?? '' : kind === 'inlineStr' ? words(body ?? '') : v;
    }
    if (row.some(x => x.trim())) out.push(row);
  }
  return out;
}
export async function readTable(f: { name: string; size: number; arrayBuffer: () => Promise<ArrayBuffer> }): Promise<string[][]> {
  if (f.size > MAX_FILE) throw new Error('This file is bigger than 10 MB. Split it.');
  if (/\.xls$/i.test(f.name)) throw new Error('This is an old Excel file. Save it as .xlsx or CSV first.');
  const b = new Uint8Array(await f.arrayBuffer()); return b[0] === 0x50 && b[1] === 0x4b ? readExcel(b) : parseCsv(new TextDecoder().decode(b));
}
const same = (x: string) => x.trim().toLowerCase().replace(/[^\p{L}\p{N}%]+/gu, ' ').trim();
/** The first row must hold the column names of the sample; the order is free. `one`: what may stand in the file only once. */
export function planOf(rows: string[][], cols: Col[], one: (v: Record<string, string>) => string, check?: (v: Record<string, string>) => string | null): Plan {
  const head = (rows[0] ?? []).map(same), where = cols.map(c => head.findIndex(h => h === same(c.name) || h === same(c.key))), missing = cols.filter((c, i) => c.must && where[i] < 0).map(c => c.name);
  const unknown = (rows[0] ?? []).filter((h, i) => h.trim() && !where.includes(i)), good: Line[] = [], bad: Plan['bad'] = [], seen = new Map<string, number>(); if (missing.length) return { good, bad, missing, unknown };
  rows.slice(1).forEach((r, i) => { const line = i + 2, v = Object.fromEntries(cols.map((c, k) => [c.key, where[k] < 0 ? '' : (r[where[k]] ?? '').trim()]));
    const empty = cols.find(c => c.must && !v[c.key]), wrong = cols.map(c => v[c.key] && c.bad?.(v[c.key])).find(Boolean) || (empty ? null : check?.(v)); const key = empty ? '' : one(v).toLowerCase(), before = seen.get(key);
    if (empty) bad.push({ line, why: `${empty.name} is empty` }); else if (wrong) bad.push({ line, why: wrong }); else if (before) bad.push({ line, why: `The same as row ${before}` });
    else { seen.set(key, line); good.push({ id: String(line), line, v }); } });
  return { good, bad, missing, unknown };
}
const cell = (x: string) => `"${(/^[=+\-@\t\r]/.test(x) && !/^[+-]?\d+(\.\d+)?$/.test(x) ? "'" : '') + x.replace(/"/g, '""')}"`;
export const sampleFile = (cols: Col[]): string => '\ufeff' + [cols.map(c => c.name), cols.map(c => c.like)].map(l => l.map(cell).join(',')).join('\r\n') + '\r\n';
export const badFile = (bad: Plan['bad']): string => '\ufeff' + [['Row', 'Why it can’t be used'], ...bad.map(b => [String(b.line), b.why])].map(l => l.map(cell).join(',')).join('\r\n') + '\r\n';
/** A day as 2027-01-31, 31/01/2027 or 31-01-2027, or as Excel counts days. */
export function dayOf(x: string): string | null {
  const t = x.trim(); let y: number, m: number, d: number; const a = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t), b = /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/.exec(t);
  if (/^\d{5}(\.0+)?$/.test(t)) return new Date(Date.UTC(1899, 11, 30) + Math.floor(Number(t)) * 86_400_000).toISOString().slice(0, 10);
  if (a) [y, m, d] = a.slice(1).map(Number); else if (b) [d, m, y] = b.slice(1).map(Number); else return null;
  const z = new Date(Date.UTC(y, m - 1, d)); return z.getUTCMonth() === m - 1 && z.getUTCDate() === d ? z.toISOString().slice(0, 10) : null;
}
/** Rows as a plain file for an address that reads one. */
export const toLines = (rows: string[][]): string => rows.map(r => r.map(x => (/[",\r\n]/.test(x) ? `"${x.replace(/"/g, '""')}"` : x)).join(',')).join('\n');
