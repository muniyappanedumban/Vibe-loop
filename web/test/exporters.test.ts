import { test } from 'node:test';
import assert from 'node:assert/strict';
import { zipBytes, xlsxFiles, crc32, printableHtml } from '../src/exporters.ts';
import { dailyRows, toCsv } from '../src/csv.ts';

// minimal reader for a stored ZIP: walks the central directory and checks each entry's CRC
function unzip(b: Uint8Array) {
  const v = new DataView(b.buffer, b.byteOffset, b.byteLength); const dec = new TextDecoder();
  const eocd = b.length - 22; assert.equal(v.getUint32(eocd, true), 0x06054b50, 'end of central directory');
  const n = v.getUint16(eocd + 10, true); let p = v.getUint32(eocd + 16, true); const out = new Map<string, string>();
  for (let i = 0; i < n; i++) {
    assert.equal(v.getUint32(p, true), 0x02014b50); const size = v.getUint32(p + 24, true), nl = v.getUint16(p + 28, true), off = v.getUint32(p + 42, true);
    const name = dec.decode(b.subarray(p + 46, p + 46 + nl)); assert.equal(v.getUint32(off, true), 0x04034b50); assert.equal(v.getUint16(off + 8, true), 0, 'stored');
    const lnl = v.getUint16(off + 26, true), data = b.subarray(off + 30 + lnl, off + 30 + lnl + size); assert.equal(crc32(data), v.getUint32(p + 16, true), `crc ${name}`);
    out.set(name, dec.decode(data)); p += 46 + nl;
  }
  return out;
}
const rows = [{ day: '2026-11-28', impressions: 1200, clicks: 34, note: '=HYPERLINK("http://x")' }, { day: '2026-11-29', impressions: 0, clicks: 2, note: '@SUM(A1)' }, { day: '2026-11-30', impressions: 5, clicks: 1, note: '-1+2' }];

test('the xlsx is a valid stored ZIP with the workbook parts', () => {
  const z = unzip(zipBytes(xlsxFiles(rows, 'Daily')));
  for (const f of ['[Content_Types].xml', '_rels/.rels', 'xl/workbook.xml', 'xl/_rels/workbook.xml.rels', 'xl/worksheets/sheet1.xml']) assert.ok(z.has(f), f);
  assert.match(z.get('xl/workbook.xml')!, /<sheet name="Daily"/);
});
test('numbers are numeric cells, text is inline strings', () => {
  const s = new Map(xlsxFiles(rows)).get('xl/worksheets/sheet1.xml')!;
  assert.match(s, /<c r="B2"><v>1200<\/v><\/c>/); assert.match(s, /<c r="B3"><v>0<\/v><\/c>/);
  assert.match(s, /<c r="A2" t="inlineStr"><is><t xml:space="preserve">2026-11-28<\/t>/);
  assert.match(s, /<c r="A1" t="inlineStr">/);   // header row is text
});
test('formula-looking text is stored as defused inline text, never a formula', () => {
  const s = new Map(xlsxFiles(rows)).get('xl/worksheets/sheet1.xml')!;
  assert.doesNotMatch(s, /<f>/); assert.doesNotMatch(s, /<c r="D\d"><v>/);
  assert.match(s, /<c r="D2" t="inlineStr"><is><t xml:space="preserve">'=HYPERLINK\(&quot;http:\/\/x&quot;\)<\/t>/);
  assert.match(s, /'@SUM\(A1\)/); assert.match(s, /'-1\+2/);
});
test('xml-breaking text and control characters are escaped', () => {
  const s = new Map(xlsxFiles([{ a: '<b>&"x"\u0001' }], 'a/b:c')).get('xl/worksheets/sheet1.xml')!;
  assert.match(s, /&lt;b&gt;&amp;&quot;x&quot;<\/t>/); assert.match(new Map(xlsxFiles([{ a: 1 }], 'a/b:c')).get('xl/workbook.xml')!, /name="a b c"/);
});
test('the printable page escapes < > & " (no HTML injection) and has no script', () => {
  const h = printableHtml('<img src=x onerror=alert(1)>', [{ '<th>': '<script>alert(1)</script>', b: 'a & "b"' }], '"><svg onload=x>', new Date(0));
  assert.doesNotMatch(h, /<script|<img|<svg|<th>&/i); assert.match(h, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/); assert.match(h, /a &amp; &quot;b&quot;/);
  assert.match(h, /<th scope="col">&lt;th&gt;<\/th>/);
});
test('daily rows: CSV unchanged by the move, rupees with 2 decimals', () => {
  const d = dailyRows([{ day: 'd', impressions: 1, clicks: 0, spend: 12345 } as { spend: number }]);
  assert.equal(toCsv(d), 'day,impressions,clicks,spend,spend_inr\nd,1,0,,123.45');
});
