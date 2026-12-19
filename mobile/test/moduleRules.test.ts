import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openNow, inLang, mustAsk, istNow } from '../src/lib/moduleRules';

const at = (iso: string) => new Date(iso);      // UTC; India is +5:30
test('India time and day (Monday = 0)', () => { assert.deepEqual(istNow(at('2026-12-21T03:30:00Z')), { day: 0, min: 540 }); assert.deepEqual(istNow(at('2026-12-20T20:00:00Z')), { day: 0, min: 90 }); });
test('no hours = open; inside and outside a window', () => {
  assert.equal(openNow(undefined), true);
  const h = [{ days: [0, 1, 2, 3, 4, 5, 6], from: '09:00', to: '21:00' }];
  assert.equal(openNow(h, at('2026-12-21T03:30:00Z')), true); assert.equal(openNow(h, at('2026-12-21T16:00:00Z')), false);
});
test('a window past midnight and days', () => {
  const late = [{ days: [5], from: '21:00', to: '02:00' }];      // Saturday night
  assert.equal(openNow(late, at('2026-12-26T16:00:00Z')), true); assert.equal(openNow(late, at('2026-12-26T19:30:00Z')), true); assert.equal(openNow(late, at('2026-12-21T16:00:00Z')), false);
});
test('language falls back to English; must-read until this version is read', () => {
  assert.equal(inLang({ en: 'Be kind', ta: '' }, 'ta'), 'Be kind');
  const cfg = { items: { shop: { rules: { en: 'x' }, mustRead: true, v: 2 } }, read: { shop: 1 }, off: [] };
  assert.equal(mustAsk(cfg, 'shop'), true); assert.equal(mustAsk({ ...cfg, read: { shop: 2 } }, 'shop'), false);
});
