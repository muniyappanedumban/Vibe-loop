// Radius ads: a coarse point only with location ALREADY granted, never asked for, never in Hush, never on web.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { adAreaQuery, coarse, forgetAdArea } from '../src/lib/adArea.ts';
const loc = (granted: boolean) => { const calls: string[] = []; return { calls, getForegroundPermissionsAsync: async () => { calls.push('get'); return { granted }; }, requestForegroundPermissionsAsync: async () => { calls.push('REQUEST'); return { granted: true }; },
  getLastKnownPositionAsync: async () => { calls.push('last'); return { coords: { latitude: 12.12789, longitude: 78.15831 } }; }, getCurrentPositionAsync: async () => { calls.push('FIX'); return null; } }; };
test('granted before: 2-decimal point; never asks, never a fresh fix', async () => {
  forgetAdArea(); const L = loc(true); assert.equal(await adAreaQuery('feed', 'ios', L), '&lat=12.13&lng=78.16'); assert.deepEqual(L.calls, ['get', 'last']);
});
test('not granted: nothing, and no prompt', async () => { forgetAdArea(); const L = loc(false); assert.equal(await adAreaQuery('feed', 'android', L), ''); assert.ok(!L.calls.includes('REQUEST')); });
test('Hush places and web: nothing at all', async () => { forgetAdArea(); const L = loc(true); assert.equal(await adAreaQuery('hush_chats', 'ios', L), ''); assert.equal(await adAreaQuery('feed', 'web', L), ''); assert.deepEqual(L.calls, []); });
test('never stored, never asks for location anywhere in the file', () => {
  const s = fs.readFileSync(new URL('../src/lib/adArea.ts', import.meta.url), 'utf8');
  assert.doesNotMatch(s, /AsyncStorage|SecureStore|request\w*Permissions|getCurrentPosition/); assert.equal(coarse(1.005, 2.004), '&lat=1.00&lng=2.00');
});
