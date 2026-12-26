// Radius ads: a coarse point only with location ALREADY granted, never asked for, never in Hush, never on web.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { adAreaQuery, coarse, forgetAdArea } from '../src/lib/adArea.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const loc = (granted: boolean) => { const calls: string[] = []; return { calls, getForegroundPermissionsAsync: async () => { calls.push('get'); return { granted }; }, requestForegroundPermissionsAsync: async () => { calls.push('REQUEST'); return { granted: true }; },
  getLastKnownPositionAsync: async () => { calls.push('last'); return { coords: { latitude: 12.12789, longitude: 78.15831 } }; }, getCurrentPositionAsync: async () => { calls.push('FIX'); return null; } }; };
test('granted before: 2-decimal point; never asks, never a fresh fix', async () => {
  forgetAdArea(); const L = loc(true); assert.equal(await adAreaQuery('feed', 'ios', L), '&lat=12.13&lng=78.16'); assert.deepEqual(L.calls, ['get', 'last']);
});
test('not granted: nothing, and no prompt', async () => { forgetAdArea(); const L = loc(false); assert.equal(await adAreaQuery('feed', 'android', L), ''); assert.ok(!L.calls.includes('REQUEST')); });
test('Hush places and web: nothing at all', async () => { forgetAdArea(); const L = loc(true); assert.equal(await adAreaQuery('hush_chats', 'ios', L), ''); assert.equal(await adAreaQuery('feed', 'web', L), ''); assert.deepEqual(L.calls, []); });
test('never stored, never asks for location anywhere in the file', () => {
  const s = __RFS(new URL('../src/lib/adArea.ts', import.meta.url), 'utf8');
  assert.doesNotMatch(s, /AsyncStorage|SecureStore|request\w*Permissions|getCurrentPosition/); assert.equal(coarse(1.005, 2.004), '&lat=1.00&lng=2.00');
});
test('sponsored card: text templates are exactly the server TEXT_STYLES; one sound plays only on tap; cover image is the picture', () => {
  const s = __RFS(new URL('../src/components/Sponsored.tsx', import.meta.url), 'utf8');
  const names = [...s.slice(s.indexOf('export const TEXT_LOOK')).split('};')[0].matchAll(/(\w+): \{ bg/g)].map(m => m[1]);
  assert.deepEqual(names, ['classic', 'bold', 'spotlight', 'minimal', 'announcement', 'offer', 'hiring', 'event']);   // backend/app/routes_ad_creatives.py TEXT_STYLES
  assert.match(s, /<AudioPlayer url=\{abs\(snd\.url\)!\}/); assert.match(s, /const adPic = \(ad: Ad \| null\) => adMedia\(ad, 'image'\)\?\.url \?\? \(isVideoUrl\(ad\?\.mediaUrl\) \? undefined : ad\?\.mediaUrl\);/); assert.equal((s.match(/const img = abs\(adPic\(ad\)\)/g) ?? []).length, 2);   // a video file is never drawn as the picture
  assert.doesNotMatch(__RFS(new URL('../src/components/AudioPlayer.tsx', import.meta.url), 'utf8'), /autoplay|shouldPlay: true|player\.play\(\);\s*\}, \[\]/i);
});
