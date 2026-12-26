import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addRow, asTable, BILL, MOST_COLUMNS, roomFor, type PaperRow } from '../src/lib/papersTable';

test('bills keep the seven columns, also with nothing read', () => {
  const t = asTable(addRow([], { columns: BILL, cells: ['', 'Ravi Stores', '', '', '', '560.00'], read: true }), 'bill');
  assert.deepEqual(t.columns, BILL); assert.deepEqual(t.rows, [['', 'Ravi Stores', '', '', '', '560.00', '']]); assert.deepEqual(asTable([], 'bill').rows, []);
});
test('the columns are those of the server', () => {
  const py = readFileSync(new URL('../../backend/app/raji_paper.py', import.meta.url), 'utf8'); assert.deepEqual(JSON.parse(`[${/^BILL = \((.*)\)$/m.exec(py)![1]}]`), BILL);
});
test('forms with different lines share one table and no value moves', () => {
  let r: PaperRow[] = addRow([], { columns: ['Name', 'Town'], cells: ['Ravi', 'Salem'], read: true }); r = addRow(r, { columns: ['name', 'Age'], cells: ['Asha', '30'], read: true }); r = addRow(r, { columns: [], cells: [], read: false });
  assert.deepEqual(asTable(r, 'form'), { columns: ['Name', 'Town', 'Age'], rows: [['Ravi', 'Salem', ''], ['Asha', '', '30'], ['', '', '']] });
  const many = Array.from({ length: 60 }, (_, i) => `L${i}`); assert.equal(asTable([{ read: true, cells: Object.fromEntries(many.map(x => [x, 'v'])) }], 'form').columns.length, MOST_COLUMNS);
});
test('hiding is asked first, and only named apps of the server are shown in the new pages', () => {
  const post = readFileSync(new URL('../src/ideas/Post.tsx', import.meta.url), 'utf8'), more = readFileSync(new URL('../src/ideas/CrossMore.tsx', import.meta.url), 'utf8');
  assert.match(post, /sure: true/); assert.match(post, /hide_sure/); assert.doesNotMatch(more, /Instagram|YouTube|Facebook|Telegram|Threads/);
});

test('no more photos are chosen than RAJI can still read today', () => {
  assert.deepEqual([roomFor(0, null), roomFor(0, 3), roomFor(195, null), roomFor(195, 0), roomFor(200, 9)], [10, 3, 5, 0, 0]);
});
