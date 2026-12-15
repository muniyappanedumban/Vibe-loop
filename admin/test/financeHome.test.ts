// Finance Centre additions (financeHome.ts): every linked money page exists in the admin page list; money shows in rupees; India's day.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { MONEY_PAGES, rupees, todayIST } from '../src/financeHome';

test('every money page link leads to a real admin page, once', () => {
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  for (const [k] of MONEY_PAGES) assert.ok(app.includes(`['${k}', '`), k);
  assert.equal(new Set(MONEY_PAGES.map(x => x[0])).size, MONEY_PAGES.length);
});
test('rupees from paise, minus shown; the day is India\'s', () => {
  assert.equal(rupees(123456), '₹1,234.56'); assert.equal(rupees(-500), '−₹5.00');
  assert.equal(todayIST(Date.UTC(2026, 11, 15, 19, 0)), '2026-12-16');
});
