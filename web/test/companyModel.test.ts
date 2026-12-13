import { test } from 'node:test';
import assert from 'node:assert/strict';
import { asRupees, companyOn, dayEnd, dayStart, equal, full, istToday, paise, payAddress, requestOn, scopeWords, SECTION, tabs, tone } from '../src/companyModel.ts';

test('off unless the server says exactly true', () => {
  for (const v of [undefined, null, {}, { enterprise: 'true' }, { enterprise: 1 }]) assert.equal(companyOn(v as never), false);
  assert.equal(companyOn({ enterprise: true }), true); assert.equal(requestOn({ entRequestForm: true }), false); assert.equal(requestOn({ enterprise: true, entRequestForm: true }), true);
});
test('rupees become whole paise, or are refused', () => {
  assert.equal(paise('1,250.5'), 125050); assert.equal(paise('₹ 0.29'), 29); assert.equal(paise(''), null);
  for (const bad of ['-5', '1.234', 'abc', '1e5', '99999999999']) assert.ok(Number.isNaN(paise(bad)), bad);
  assert.equal(asRupees(125050), '1250.50'); assert.equal(asRupees(500), '5'); assert.equal(asRupees(null), '');
});
test('equal parts add up to the paisa', () => { assert.deepEqual(equal(300001, 3), [100001, 100000, 100000]); assert.equal(equal(99, 7).reduce((a, b) => a + b, 0), 99); assert.deepEqual(equal(5, 0), []); });
test('tabs: only pages this site has, brands and branches are one', () => {
  assert.deepEqual(tabs(['dashboard', 'brands', 'branches', 'rji', 'later', 'settings']), ['dashboard', 'branches', 'rji', 'settings']); assert.ok(Object.values(SECTION).every(Boolean));
});
test("a person's part in words; nothing is never shown as everything", () => {
  const n = (i: string) => i.toUpperCase(); assert.equal(scopeWords(null, n), 'Whole company');
  assert.equal(scopeWords({ all: false, brandIds: [], branchIds: [], zones: [] }, n), 'Nothing yet'); assert.equal(scopeWords({ all: false, brandIds: ['a'], branchIds: ['x'], zones: ['North'] }, n), 'A, Zone North, 1 branch');
});
test('how full a budget is', () => { assert.equal(full(50, null), null); assert.equal(full(0, 0), 100); assert.equal(full(799, 1000), 79); assert.equal(tone(80), 'warn'); assert.equal(tone(100), 'bad'); assert.equal(tone(null), 'ok'); });
test('days are India days', () => { assert.equal(istToday(0, Date.parse('2026-12-13T19:00:00Z')), '2026-12-14'); assert.ok(dayEnd('2026-12-14') - dayStart('2026-12-14') === 86_340_000); });
test('a payment page is https or this computer, by its whole host', () => {
  for (const ok of ['https://pay.example/x', 'http://127.0.0.1:8000/pay', 'http://localhost/pay']) assert.equal(payAddress(ok), true, ok);
  for (const bad of ['http://127.0.0.1.other.site/', 'http://localhost.other.site/', 'http://localhost@other.site/', 'https://a@other.site/', 'http://pay.example/', 'javascript:alert(1)', '/pay', '']) assert.equal(payAddress(bad), false, bad);
});
