import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Fragment, createElement as h, type ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { firstLines, mayBeCut, nextSort, orderOf, rowsOf, sorted, sortNames, startsDown, valueOf } from '../src/tableSort.ts';

const NOW = Date.UTC(2026, 11, 26, 7); const at = (s: string) => valueOf(s, NOW)?.v as number;
const row = (k: string, ...c: ReactNode[]) => h('tr', { key: k }, ...c.map((x, i) => h('td', { key: i }, x)));
const table = (rows: ReactNode, heads: ReactNode[] = ['Who', 'Paid'], props = {}) => h('table', props, h('thead', null, h('tr', null, ...heads.map((x, i) => h('th', { key: i }, x)))), h('tbody', null, rows)) as any;
const ROWS = [row('a', 'Asha', '₹5'), row('b', 'Ravi', '₹1,200'), row('c', 'Devi', '—')];

test('money, counts and shares compare as numbers; nothing and a dash stay last both ways', () => {
  const c = ['₹1,234.50', '₹99', '—', '−₹5', '₹2 lakh', '']; assert.deepEqual(orderOf(c, false, NOW), [3, 1, 0, 4, 2, 5]); assert.deepEqual(orderOf(c, true, NOW), [4, 0, 1, 3, 2, 5]);
  assert.deepEqual(orderOf(['12%', '9%', '100%'], false, NOW), [1, 0, 2]); assert.deepEqual(orderOf([null, 'b', 'A', 'file 10', 'file 9'], false, NOW), [2, 1, 4, 3, 0]);
});
test('times compare as times in every way the admin writes them; without a year it is the nearest one', () => {
  assert.ok(at('5 min ago') > at('2 h ago') && at('2 h ago') > at('3 d ago') && at('just now') > at('5 min ago')); assert.ok(at('26 Dec, 06:12 am IST') < at('26 Dec, 01:05 pm IST'));
  assert.ok(at('5 Jan') > at('26 Dec') && at('28 Nov') < at('26 Dec')); assert.ok(at('26 Dec 2025') < at('1 Jan 2026, 12:00 am')); assert.equal(at('26/12/2026, 6:12:33 am'), at('2026-12-26 06:12:33')); assert.equal(valueOf('12 marks', NOW)?.kind, 'num'); assert.equal(valueOf('never', NOW), null);
});
test('first press: newest or largest on top, words from A; the second turns it, the third gives the own order back', () => {
  assert.equal(startsDown(['₹5', '—', '₹9'], NOW), true); assert.equal(startsDown(['open', '5'], NOW), false); assert.equal(startsDown(['', '—'], NOW), false);
  const one = nextSort(null, 1, true), two = nextSort(one, 1, true); assert.deepEqual([one, two, nextSort(two, 1, true), nextSort(two, 0, false)], [{ col: 1, down: true }, { col: 1, down: false }, null, { col: 0, down: false }]);
});
test('the rows move whole, with a button in each named head and the direction said', () => {
  const t = table(ROWS), names = sortNames(t)!; assert.deepEqual(names, ['Who', 'Paid']); const keys = rowsOf(t).map(r => String(r.key));
  const out = renderToStaticMarkup(sorted(t, names, { col: 1, down: true }, [keys[1], keys[0], keys[2]], n => h('button', null, n)));
  assert.match(out, /<th>\s*<button>Who<\/button><\/th><th aria-sort="descending"><button>Paid<\/button>/); assert.ok(out.indexOf('Ravi') < out.indexOf('Asha') && out.indexOf('Asha') < out.indexOf('Devi'));
});
test('a group of lines moves together; a page with other lines than expected is not sorted', () => {
  const Part = () => row('x'); const rows = rowsOf(table([h(Fragment, { key: 1 }, row('a'), row('a2')), h(Part, { key: 2 }), row('c')])); assert.deepEqual(firstLines(rows, 4), [0, 2, 3]); assert.equal(firstLines(rows, 5), null);
});
test('left alone: under three rows, an order that means something, days as heads, a picture as the only name', () => {
  for (const t of [table(ROWS.slice(1)), table(ROWS, ['Order', 'Who']), table(ROWS, ['Who', 'Paid'], { 'data-sort': 'off' }), table(ROWS, ['Who', '12-24', '25+']), table(ROWS, [h('i', null, 'x'), 'Paid'])]) assert.equal(sortNames(t), null);
});

test('a table with as many rows as the server ever sends says there may be more, unless it has its own "Load more"', () => {
  assert.equal(mayBeCut(200, ['Save', 'Columns']), true); assert.equal(mayBeCut(199, []), false); assert.equal(mayBeCut(37, []), false);
  assert.equal(mayBeCut(100, ['Load more']), false); assert.equal(mayBeCut(500, ['Older']), false); assert.equal(mayBeCut(500, ['Remove', 'More settings']), true); assert.equal(mayBeCut(300, ['Next 200']), false);
});
