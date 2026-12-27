import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deflateRawSync } from 'node:zlib';
import { badFile, dayOf, planOf, readExcel, readTable, sampleFile, type Col } from '../src/tableFile.ts';
import { parseCsv } from '../src/csvImport.ts';
import { inParts, merge, oneByOne, outcome } from '../src/bulkRun.ts';

const zip = (files: Record<string, string>) => { const out: Buffer[] = [], dir: Buffer[] = []; let at = 0;
  for (const [n, text] of Object.entries(files)) { const name = Buffer.from(n), raw = Buffer.from(text), z = deflateRawSync(raw), h = Buffer.alloc(30), c = Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(8, 8); h.writeUInt32LE(z.length, 18); h.writeUInt32LE(raw.length, 22); h.writeUInt16LE(name.length, 26); out.push(h, name, z);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(8, 10); c.writeUInt32LE(z.length, 20); c.writeUInt32LE(raw.length, 24); c.writeUInt16LE(name.length, 28); c.writeUInt32LE(at, 42); dir.push(c, name); at += 30 + name.length + z.length; }
  const d = Buffer.concat(dir), e = Buffer.alloc(22); e.writeUInt32LE(0x06054b50, 0); e.writeUInt16LE(Object.keys(files).length, 10); e.writeUInt32LE(d.length, 12); e.writeUInt32LE(at, 16); return new Uint8Array(Buffer.concat([...out, d, e])); };
const COLS: Col[] = [{ key: 'handle', name: 'Person', must: true, like: '@ravi' }, { key: 'pct', name: 'Per cent', like: '-5', bad: v => (/^-?\d+$/.test(v) ? null : 'Per cent is a whole number') }];

test('an Excel file: shared words, words in the cell, numbers, gaps, and signs written in code', async () => {
  const b = zip({ 'xl/worksheets/sheet2.xml': '<row><c r="A1"><v>9</v></c></row>', 'xl/sharedStrings.xml': '<sst><si><t>Person</t></si><si><r><t xml:space="preserve">Tea &amp; </t></r><r><t>Coffee</t></r></si><si/></sst>',
    'xl/worksheets/sheet1.xml': '<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>Per cent</t></is></c></row><row r="2"/><row r="3"><c r="A3" s="1" t="s"><v>1</v></c><c r="B3" s="4"/><c r="C3"><v>-5</v></c></row></sheetData>' });
  assert.deepEqual(await readExcel(b), [['Person', '', 'Per cent'], ['Tea & Coffee', '', '-5']]);
  assert.deepEqual(await readTable({ name: 'a.xlsx', size: b.length, arrayBuffer: async () => b.slice().buffer }), await readExcel(b));
  await assert.rejects(readExcel(new Uint8Array(40)), /not an Excel file/); await assert.rejects(readTable({ name: 'a.xls', size: 1, arrayBuffer: async () => new ArrayBuffer(1) }), /old Excel/);
});
test('the look at a file: any order of columns, what is empty, wrong or given twice', () => {
  const p = planOf([['per cent', 'PERSON', 'Shoe'], ['5', '@a', ''], ['x', '@b'], ['', ''], ['1', '@A'], ['', '@c']], COLS, v => v.handle, v => (v.handle === '@c' ? 'Not this one' : null));
  assert.deepEqual(p.good, [{ id: '2', line: 2, v: { handle: '@a', pct: '5' } }]); assert.deepEqual(p.unknown, ['Shoe']);
  assert.deepEqual(p.bad, [{ line: 3, why: 'Per cent is a whole number' }, { line: 4, why: 'Person is empty' }, { line: 5, why: 'The same as row 2' }, { line: 6, why: 'Not this one' }]);
  assert.deepEqual(planOf([['Name'], ['x']], COLS, v => v.handle).missing, ['Person']);
});
test('the sample can be read back and a cell never runs as a formula', () => {
  assert.equal(planOf(parseCsv(sampleFile(COLS)), COLS, v => v.handle).bad.length, 0); assert.match(badFile([{ line: 2, why: '=1+1' }]), /"'=1\+1"/); assert.match(sampleFile(COLS), /"-5"/);
});
test('days as people and Excel write them', () => { assert.deepEqual(['2027-01-31', '31/01/2027', '31-1-2027', '46418', '31/02/2027', 'soon'].map(dayOf), ['2027-01-31', '2027-01-31', '2027-01-31', '2027-01-31', null, null]); });
test('sent to a second person is not a failure, so "Retry" never asks twice', async () => {
  const wait = Object.assign(new Error('Sent for approval'), { name: 'ApprovalPending' }); const a = await oneByOne(['a', 'b', 'c'], async id => { if (id === 'b') throw wait; if (id === 'c') throw new Error('No'); });
  const o = outcome(['a', 'b', 'c'], a); assert.deepEqual(o, { done: ['a', 'b'], failed: [{ id: 'c', reason: 'No' }], asked: ['b'] });
  assert.deepEqual(merge(o, { done: ['c'], failed: [], asked: ['c'] }), { done: ['a', 'b', 'c'], failed: [], asked: ['b', 'c'] }); assert.deepEqual((await inParts(['a', 'b'], 1, ids => oneByOne(ids, async () => { throw wait; }))).asked, ['a', 'b']);
});
