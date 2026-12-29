import { test } from 'node:test';
import assert from 'node:assert/strict';
import { barAt, cellText, indiaDay, isVideo, marks, changes, filledIn, fieldValue, nextRule, opensAtOnce, ruleWord, tabPairs, tabsOf, type Field, type Home } from '../src/shopDesk.ts';

const home = (o: Partial<Home>): Home => ({ on: false, desks: [], tiles: [], switches: true, places: true, roles: true, ...o });
const d = (key: string, group: string) => ({ key, name: key, group });
test('while the shop is off only the opening is listed, and a person without a right sees nothing', () => {
  const t = tabsOf(home({ desks: [d('opening', 'Switches'), d('history', 'History')] })); assert.deepEqual(t.map(x => x.name), ['Places', 'Switches', 'Staff', 'History']);
  assert.deepEqual(t[1].desks.map(x => x.key), ['@switches', '@must', 'opening']); assert.deepEqual(tabsOf(home({ switches: false, places: false, roles: false })), []);
});
test('desks of one group share a tab, in the owner\'s order; an unknown group still shows', () => {
  const t = tabsOf(home({ on: true, desks: [d('history', 'History'), d('rules', 'Plans and fees'), d('products', 'Products'), d('reviews', 'Products'), d('x', 'New one')] }));
  assert.deepEqual(t.map(x => x.name), ['Today', 'Products', 'Plans and fees', 'Places', 'Switches', 'Staff', 'History', 'New one']); assert.deepEqual(t[1].desks.map(x => x.key), ['products', 'reviews']);
});
test('tabs of a desk come as pairs or as key and name', () => assert.deepEqual(tabPairs([['a', 'A'], { key: 'b', name: 'B' }]), [['a', 'A'], ['b', 'B']]));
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
test('the calendar: a bar stays inside the shown days and can always be pressed; days are days in India', () => {
  const D = 86_400_000; assert.deepEqual(barAt({ from: 0, until: 7 * D }, 0, 14 * D), { left: 0, width: 50 }); assert.deepEqual(barAt({ from: -D, until: 99 * D }, 0, 10 * D), { left: 0, width: 100 }); assert.ok(barAt({ from: 5, until: 6 }, 0, 365 * D).width >= 2);
  assert.equal(indiaDay(Date.parse('2026-12-21T18:30:00Z')), '2026-12-22'); assert.equal(marks(0, 7 * D).length, 7); assert.ok(marks(0, 365 * D).length < 15); assert.ok(isVideo('/media/a.mp4?sig=1') && !isVideo('/media/a.jpg'));
});
test('"Add a fee" and "Add a plan" show their fields at once; a thing that exists waits for a press', () => {
  const add = [{ key: 'add', fields: [{ key: 'kind' }] }];
  assert.equal(opensAtOnce('new', add), 'add'); assert.equal(opensAtOnce('fee_1', add), null);
  assert.equal(opensAtOnce('new', [{ key: 'add' }]), null); assert.equal(opensAtOnce('new', [...add, { key: 'x', fields: [{}] }]), null); assert.equal(opensAtOnce('new', undefined), null);
});
