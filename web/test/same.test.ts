import test from 'node:test';
import assert from 'node:assert/strict';
import { daysOf, noticeLink, qrLink, same, scans, type Week } from '../src/sameModel.ts';
test('both switches are needed', () => { assert.ok(!same(null)); assert.ok(!same({ adBundles: true }, 'adBundles')); assert.ok(!same({ adsSamePages: true }, 'adBundles')); assert.ok(same({ adsSamePages: true, adBundles: true }, 'adBundles')); });
test('a notice links only to a page of the website', () => { assert.equal(noticeLink('Business'), '#/campaigns'); assert.equal(noticeLink('BusinessBilling'), '#/billing'); assert.equal(noticeLink('toString'), null); assert.equal(noticeLink('https://x.in'), null); assert.equal(noticeLink(null), null); });
test('codes', () => { assert.equal(qrLink('https://a.in/', '/q/x'), 'https://a.in/q/x'); assert.equal(scans({ a: 2, b: 3, c: -1 }), 5); assert.equal(scans(null), 0); });
test('a week has seven days in India time, a running ad stands on the first', () => {
  const from = Date.UTC(2026, 11, 13, 18, 30), w: Week = { from, until: from + 7 * 86_400_000, festivals: [{ name: 'X', at: from + 86_400_000, states: [] }], items: [{ kind: 'ad', id: 'a', title: 'A', at: from - 1e9, until: null, state: 'active', waits: null }, { kind: 'post', id: 'p', title: 'P', at: from + 2 * 86_400_000 - 1, until: null, state: 'planned', waits: null }] };
  const d = daysOf(w); assert.equal(d.length, 7); assert.deepEqual(d[0].items.map(x => x.id), ['a']); assert.deepEqual(d[1].items.map(x => x.id), ['p']); assert.equal(d[1].festivals.length, 1);
});
