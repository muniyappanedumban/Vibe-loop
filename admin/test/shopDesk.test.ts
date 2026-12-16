import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cellText, changes, filledIn, fieldValue, nextRule, ruleWord, tabsOf, type Field, type Home } from '../src/shopDesk.ts';

const home = (o: Partial<Home>): Home => ({ on: false, desks: [], tiles: [], switches: true, places: true, roles: true, ...o });
const d = (key: string, group: string) => ({ key, name: key, group });
test('while the shop is off only the opening is listed, and a person without a right sees nothing', () => {
  assert.deepEqual(tabsOf(home({ desks: [d('history', 'History')] })).map(t => t.name), ['Places', 'Switches', 'Must-have', 'Staff', 'History']);
  assert.deepEqual(tabsOf(home({ switches: false, places: false, roles: false })), []);
});
test('desks of one group share a tab; rules for places sit with the places', () => {
  const t = tabsOf(home({ on: true, desks: [d('products', 'Products'), d('kinds', 'Products'), d('stockRules', 'Places'), d('history', 'History')] }));
  assert.deepEqual(t.map(x => x.name), ['Today', 'Products', 'Places', 'Switches', 'Must-have', 'Staff', 'History']);
  assert.deepEqual(t[1].desks.map(x => x.key), ['products', 'kinds']); assert.deepEqual(t[2].desks.map(x => x.key), ['stockRules']);
});
test('rules for places are still reachable for somebody who may not change services', () =>
  assert.deepEqual(tabsOf(home({ places: false, switches: false, roles: false, desks: [d('stockRules', 'Places')] })).map(x => x.name), ['Places']));
test('cells: money from paise, not set is never 0', () => {
  assert.equal(cellText({ paise: 18640000 }), '₹1,86,400'); assert.equal(cellText({ paise: 4950 }), '₹49.50'); assert.equal(cellText({ unset: true }), 'Not set'); assert.equal(cellText({ paise: 0 }), '₹0'); assert.equal(cellText(null), '');
});
const f: Field[] = [{ key: 'fee', name: 'Fee', kind: 'paise', value: null }, { key: 'days', name: 'Days', kind: 'number', value: 7 }, { key: 'law', name: 'Law', kind: 'switch', value: true, locked: true }];
test('a typed amount becomes whole paise; empty means not set; a locked rule is never sent', () => {
  assert.deepEqual(fieldValue(f[0], '19.99'), { value: 1999 }); assert.deepEqual(fieldValue(f[0], ' '), { value: null }); assert.ok(fieldValue(f[0], '1,00').problem); assert.ok(fieldValue(f[0], '-5').problem);
  assert.deepEqual(changes(f, { fee: '', days: '7', law: false }), { values: {}, names: [], problem: null });
  assert.deepEqual(changes(f, { fee: '0', days: '' }), { values: { fee: 0, days: null }, names: ['Fee', 'Days'], problem: null });
  assert.ok(changes(f, { days: 'x' }).problem);
});
test('a place: open, closed, as around it', () => {
  assert.deepEqual([undefined, true, false].map(nextRule), [true, false, null]); assert.equal(ruleWord(undefined, false), 'Closed, as around it'); assert.equal(ruleWord(true, true), 'Open');
});
test('extra answers of an action: a must-have one is asked for, the rest may stay empty', () => {
  const x = [{ key: 'name', name: 'Name', kind: 'text' as const, value: null, must: true }, { key: 'off', name: 'Money off', kind: 'paise' as const, value: null }];
  assert.ok(filledIn(x, {}).problem); assert.deepEqual(filledIn(x, { name: ' Kaveri ', off: '60' }), { values: { name: 'Kaveri', off: 6000 }, problem: null }); assert.deepEqual(filledIn(x, { name: 'K' }).values, { name: 'K', off: null });
});
