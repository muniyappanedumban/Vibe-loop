// The page names RAJI knows in the chat are the app's own menus and gates: this fails when a page or a switch was added and the file was not written again.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FILE, pages, text } from '../scripts/raji-pages.mjs';
const real = new Set([...readFileSync(new URL('../../admin/src/appScreens.ts', import.meta.url), 'utf8').matchAll(/'(\w+)'/g)].map(m => m[1]!));
test('raji_pages.json is written from the app of today (node --import ./test/resolve-ts.mjs scripts/raji-pages.mjs)', () => assert.equal(readFileSync(FILE, 'utf8'), text()));
test('every page is real and keeps the switches of the app', () => {
  const p = pages() as Record<string, { t: string; needs: string[] }>;
  for (const r of Object.keys(p)) assert.ok(real.has(r), r);
  assert.deepEqual(p.ShopGifts!.needs, ['shop', 'shopGifts']); assert.deepEqual(p.MyBookings!.needs, ['myBookings']); assert.equal(p.Payments, undefined); assert.equal(p.BoostCreate, undefined);
});
