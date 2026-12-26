// The store's own side: the rules its pages follow.
import test from 'node:test'; import assert from 'node:assert/strict';
import { dayBefore, fromPaise, goodDay, goodTime, hostOf, hourLines, missing, newKey, sameDays, sees, toCount, toPaise } from '../src/shop/storeRules';
import { LOGO_COLOURS, initials } from '../src/shop/logoRules';

test('money and counts are whole, or refused', () => {
  assert.equal(toPaise('1,250.50'), 125050); assert.equal(toPaise(''), null); for (const x of ['0', 'abc', '1.234', '-5']) assert.equal(toPaise(x), undefined); assert.equal(fromPaise(4500), '45'); assert.equal(fromPaise(4550), '45.50');
  assert.equal(toCount('12'), 12); assert.equal(toCount('1.5'), undefined); assert.notEqual(newKey(), newKey());
});
test('hours and days', () => {
  assert.equal(goodTime('9'), '09:00'); assert.equal(goodTime('9.30'), '09:30'); assert.equal(goodTime('25'), null);
  assert.deepEqual(hourLines(sameDays(['mon', 'tue', 'wed'], '09:00', '20:00')), [{ days: ['mon', 'tue', 'wed'], times: '09:00–20:00' }]);
  assert.ok(goodDay('2027-01-14')); assert.ok(!goodDay('2027-02-30')); assert.ok(!goodDay('14-01-2027')); assert.equal(dayBefore('2027-01-01'), '2026-12-31'); assert.equal(hostOf('https://www.kaveri.in/x'), 'kaveri.in');
});
test('each person sees only what the work needs', () => {
  assert.ok(sees('owner', 'people') && !sees('manager', 'people') && sees('manager', 'money') && !sees('orders', 'money') && sees('accounts', 'money') && !sees('stock', 'settings'));
  assert.deepEqual(missing('who', {}), ['kind', 'name']);
});
test('a logo: whole letters, and colours that can be read', () => {
  assert.equal(initials('Sri Kaveri Foods'), 'KF'); assert.equal(initials('The'), 'T'); assert.equal(initials(''), 'S'); assert.equal(initials('காவேரி'), 'கா');
  const lum = (h: string) => { const c = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
  for (const [a, b] of LOGO_COLOURS) { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); assert.ok((x + 0.05) / (y + 0.05) >= 7, a); }
});
test('shopQuickStock: sold out only when counted and nothing is free', async () => {
  const { soldOut } = await import('../src/shop/storeRules.ts');
  assert.equal(soldOut({ stock: null, variants: [] }), false); assert.equal(soldOut({ stock: 0, variants: [] }), true); assert.equal(soldOut({ stock: 3, variants: [] }), false);
  assert.equal(soldOut({ stock: null, variants: [{ active: true, stock: 0 }, { active: false, stock: 5 }] }), true); assert.equal(soldOut({ stock: null, variants: [{ active: true, stock: 0 }, { active: true, stock: null }] }), false);
});
