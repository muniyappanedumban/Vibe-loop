import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Fragment, createElement as h, type ReactNode } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { arrange, headsOf, placesOf, withColumns, type El } from '../src/tableView.ts';

const HEADS = ['Who', 'State', 'Amount', 'When', 'Why'];
const tr = (...cells: ReactNode[]) => h('tr', { key: String(cells[0]) }, ...cells.map((c, i) => h('td', { key: i }, c)));
const table = (rows: ReactNode, heads: ReactNode[] = [...HEADS.map(x => h('th', null, x)), h('th')], props = {}) => h('table', props, h('thead', null, h('tr', null, ...heads)), h('tbody', null, rows)) as El;
const cells = (t: ReactNode) => [...renderToStaticMarkup(h('div', null, t)).matchAll(/<tr>(.*?)<\/tr>/g)].map(m => [...m[1].matchAll(/<t[hd]( colspan="\d+")?>(.*?)<\/t[hd]>/gi)].map(c => c[2] + (c[1] ?? '')));
const ROWS = [tr('Asha', 'open', '₹5', 'today', 'late', 'Pay'), tr('Ravi', 'paid', '₹9', 'monday', '', 'Open')];

test('a table with five or more named columns can be arranged; the buttons at the end keep their place', () => {
  const t = table(ROWS), heads = headsOf(t)!; assert.deepEqual(heads.map(x => x.name), [...HEADS, '']);
  const cols = { order: ['Amount', 'Who', 'State', 'When', 'Why'], hidden: ['State', 'Why'] };
  assert.deepEqual(cells(arrange(t, 6, placesOf(heads, cols))), [['Amount', 'Who', 'When', ''], ['₹5', 'Asha', 'today', 'Pay'], ['₹9', 'Ravi', 'monday', 'Open']]);
  assert.deepEqual(cells(arrange(t, 6, placesOf(heads, { order: HEADS, hidden: [] }))), cells(t));
});

test('a tick box in front stays in front; a row over all columns gets narrower; rows inside a fragment follow', () => {
  const t = table([h(Fragment, { key: 'a' }, h('tr', null, h('td', null, '☐'), ...['Asha', 'open', '₹5', 'today', 'late'].map((c, i) => h('td', { key: i }, c))), h('tr', null, h('td', { colSpan: 6 }, 'more')))], [h('th'), ...HEADS.map(x => h('th', null, x))]);
  const heads = headsOf(t)!; assert.deepEqual(cells(arrange(t, 6, placesOf(heads, { order: ['Why', 'Who', 'State', 'Amount', 'When'], hidden: ['Amount'] }))), [['', 'Why', 'Who', 'State', 'When'], ['☐', 'late', 'Asha', 'open', 'today'], ['more colSpan="5"']]);
});

test('left alone: few columns, no rows, rows of a component, days as heads, a chooser of its own, rows that do not match', () => {
  const Row = () => tr('x'); const five = HEADS.map(x => h('th', null, x));
  assert.equal(headsOf(table(tr('a', 'b', 'c', 'd'), five.slice(0, 4))), null);
  assert.equal(headsOf(table(h('tr', null, h('td', { colSpan: 5 }, 'Nothing here.')), five)), null);
  assert.equal(headsOf(table([h(Row, { key: 1 })], five)), null);
  assert.equal(headsOf(table(tr('a', 'b', 'c', 'd', 'e', 'f'), [...five, h('th', null, '12-24')])), null);
  assert.equal(headsOf(table(tr('a', 'b', 'c', 'd', 'e'), five, { 'data-columns': 'own' })), null);
  assert.equal(headsOf(table(tr('a', 'b', 'c'), five)), null);
  assert.ok(headsOf(table(tr('a', 'b', 'c', 'd', 'e'), five)));
});

test('a card shows the same nodes when there is nothing to choose, and finds a table inside boxes, not inside components', () => {
  const none = [h('p', { key: 1 }, 'x'), h('div', { key: 2 }, table(tr('a'), [h('th', null, 'One')]))]; assert.equal(withColumns(none, () => 'wrapped'), none);
  const Part = ({ children }: { children?: ReactNode }) => h('section', null, children); const found: string[] = [];
  const see = (n: ReactNode) => withColumns(n, (t, heads, key) => { found.push(`${key}:${heads!.length}`); return h('i', { key }, 'chooser'); });
  assert.equal(renderToStaticMarkup(h('div', null, see([h('p', { key: 'p' }, 'x'), h('div', { key: 'd' }, 'before', table(ROWS)), false]))), '<div><p>x</p><div>before<i>chooser</i></div></div>');
  assert.deepEqual(found, ['cols0.1.1:6']); see(h(Part, null, table(ROWS))); assert.equal(found.length, 1);
});

test('a big table that a part of its own returns brings the chooser itself: no card or gate can see it', () => {
  for (const [file, part] of [['App.tsx', 'AuditTable'], ['pages/JoiningFees.tsx', 'Past'], ['pages/PayWays.tsx', 'StatementFiles'], ['pages/PriceParts.tsx', 'PriceRules'], ['pages/PriceParts.tsx', 'PriceLine']]) {
    const src = readFileSync(new URL(`../src/${file}`, import.meta.url), 'utf8'), at = src.indexOf(`function ${part}(`);
    assert.ok(at >= 0, `${part} is in ${file}`);
    const body = src.slice(at, src.indexOf('\n}\n', at));
    assert.ok(/<Columns><table[\s\S]*<\/table><\/Columns>/.test(body), `${file} ${part}: the table is inside <Columns>`);
  }
});
