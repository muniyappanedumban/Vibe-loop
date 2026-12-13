// R114 port (from e8454ee5f, owner 28 Nov: "reports also download Excel and PDF"). No new dependency:
//  - toXlsx(): a real .xlsx (Office Open XML) written by hand: one sheet, inline strings / numbers, stored (uncompressed) ZIP.
//    Text that a spreadsheet would treat as a formula (= + - @ tab CR at the start, same rule as csv.ts) is only ever an inline
//    string cell, never a <f> formula; it also gets the same leading ' so it reads the same as the CSV export.
//  - printableHtml() / printPdf(): a clean printable table; the browser's "Save as PDF" makes the PDF. Every value is escaped.
// Pure parts tested in test/exporters.test.ts.
import { defuse } from './csv.ts';
type Row = Record<string, unknown>;

const enc = new TextEncoder();
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
export const crc32 = (b: Uint8Array) => { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };

/** A stored (method 0) ZIP of UTF-8 text files, as bytes. */
export function zipBytes(files: [string, string][]): Uint8Array {
  const parts: Uint8Array[] = []; const central: Uint8Array[] = []; let off = 0;
  for (const [name, text] of files) {
    const n = enc.encode(name), d = enc.encode(text), c = crc32(d);
    const h = new DataView(new ArrayBuffer(30)); h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint32(14, c, true); h.setUint32(18, d.length, true); h.setUint32(22, d.length, true); h.setUint16(26, n.length, true);
    parts.push(new Uint8Array(h.buffer), n, d);
    const ch = new DataView(new ArrayBuffer(46)); ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true); ch.setUint32(16, c, true); ch.setUint32(20, d.length, true); ch.setUint32(24, d.length, true); ch.setUint16(28, n.length, true); ch.setUint32(42, off, true);
    central.push(new Uint8Array(ch.buffer), n); off += 30 + n.length + d.length;
  }
  const size = central.reduce((s, x) => s + x.length, 0);
  const e = new DataView(new ArrayBuffer(22)); e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true); e.setUint32(12, size, true); e.setUint32(16, off, true);
  const all = [...parts, ...central, new Uint8Array(e.buffer)]; const out = new Uint8Array(all.reduce((s, x) => s + x.length, 0)); let p = 0;
  for (const x of all) { out.set(x, p); p += x.length; } return out;
}
export const escXml = (s: string) => s.replace(/[<>&"]/g, c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' }[c]!)).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '');
const col = (i: number) => { let s = ''; for (i++; i > 0; i = Math.floor((i - 1) / 26)) s = String.fromCharCode(65 + ((i - 1) % 26)) + s; return s; };
const columns = (rows: Row[]) => [...new Set(rows.flatMap(r => Object.keys(r)))].filter(k => rows.some(r => r[k] !== undefined));

/** The workbook's files (name → XML). Numbers are numeric cells; everything else is an inline string. */
export function xlsxFiles(rows: Row[], sheet = 'Report'): [string, string][] {
  const keys = columns(rows);
  const cell = (v: unknown, ref: string) => typeof v === 'number' && Number.isFinite(v) ? `<c r="${ref}"><v>${v}</v></c>`
    : `<c r="${ref}" t="inlineStr"><is><t xml:space="preserve">${escXml(defuse(v == null ? '' : String(v)))}</t></is></c>`;
  const data = [keys, ...rows.map(r => keys.map(k => r[k]))].map((vals, ri) => `<row r="${ri + 1}">${vals.map((v, ci) => cell(ri === 0 ? String(v) : v, `${col(ci)}${ri + 1}`)).join('')}</row>`).join('');
  const name = escXml(sheet.slice(0, 31).replace(/[\\/?*[\]:]/g, ' '));
  const x = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  return [
    ['[Content_Types].xml', `${x}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`],
    ['_rels/.rels', `${x}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
    ['xl/workbook.xml', `${x}<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="${name}" sheetId="1" r:id="rId1"/></sheets></workbook>`],
    ['xl/_rels/workbook.xml.rels', `${x}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`],
    ['xl/worksheets/sheet1.xml', `${x}<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${data}</sheetData></worksheet>`],
  ];
}
export const toXlsx = (rows: Row[], sheet = 'Report') => new Blob([zipBytes(xlsxFiles(rows, sheet)) as BlobPart], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });

/** A self-contained printable page (no script from the data; every value escaped). */
export function printableHtml(title: string, rows: Row[], note = '', at = new Date()) {
  const keys = columns(rows); const h = (v: unknown) => escXml(v == null ? '' : String(v));
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${h(title)}</title><style>body{font:12px system-ui,sans-serif;margin:24px;color:#111;background:#fff}h1{font-size:18px;margin:0 0 4px}p{color:#444;margin:0 0 12px}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #bbb;padding:4px 6px;text-align:left}th{background:#f1effc}tr{break-inside:avoid}</style></head><body>
<h1>${h(title)}</h1><p>LoopVib Ads Manager · ${h(at.toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }))} IST${note ? ' · ' + h(note) : ''}</p>
<table><thead><tr>${keys.map(k => `<th scope="col">${h(k)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${keys.map(k => `<td>${h(r[k])}</td>`).join('')}</tr>`).join('')}</tbody></table></body></html>`;
}
/** Opens the printable page and the print dialog (choose "Save as PDF"). False when a pop-up blocker stopped it. */
export function printPdf(title: string, rows: Row[], note = '') {
  const w = window.open('', '_blank'); if (!w) return false; w.opener = null;
  w.document.write(printableHtml(title, rows, note)); w.document.close(); w.focus(); w.print(); return true;
}
