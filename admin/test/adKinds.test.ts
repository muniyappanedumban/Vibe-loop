// The kinds an ad may be about stand in four places: the server's rule, the admin's switches, the website's form and the app's form. They must be the same names.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (p: string) => readFileSync(new URL(`../../${p}`, import.meta.url), 'utf8');
const names = (s: string) => [...s.matchAll(/\['([a-z_]+)', /g)].map(m => m[1]);
test('the admin has a switch for every kind the server knows, and the forms offer only such kinds', () => {
  const server = [...read('backend/app/ad_kinds.py').split('WORDS = {')[1].split('}')[0].matchAll(/"([a-z_]+)": "/g)].map(m => m[1]);
  const admin = names(read('admin/src/pages/AdsControls.tsx').split('export const KINDS = [')[1].split('] as const')[0]);
  const web = names(read('web/src/shop.tsx').split('const ABOUT: [string, string][] = [')[1].split('];')[0]), app = names(read('mobile/src/ads/shopAd.tsx').split('const ABOUT = ')[1].split(']];')[0]);
  assert.equal(server.length, 17); assert.deepEqual([...admin].sort(), [...server].sort());
  for (const [who, l] of [['web', web], ['app', app]] as const) { assert.ok(l.length > 10, who); assert.deepEqual(l.filter(k => !server.includes(k)), [], who); }
});
