import { test } from 'node:test';
import assert from 'node:assert/strict';
import { offeredTones, toneName, TONES } from '../src/lib/tonePreview';
import { readFileSync } from 'node:fs';
test('only shipped tones, once each, in the admin order; nothing set = the server default', () => {
  assert.deepEqual(offeredTones(['win', 'nope', 'win', 'dice', 3]), ['win', 'dice']);
  assert.deepEqual(offeredTones(undefined), ['point', 'win']);
  assert.deepEqual(offeredTones([]), []);
  for (const t of TONES) assert.ok(toneName(t));
});
test('every tone has its file in the app', () => {
  for (const t of TONES) assert.ok(readFileSync(new URL(`../assets/sounds/${t}.wav`, import.meta.url)).length > 0);
});
test('the screen asks the strict switch and the admin list', () => {
  const s = readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8');
  assert.match(s, /tonePreview === true/); assert.match(s, /defaults\?\.hush\?\.tones/); assert.match(s, /offeredTones\(raw\)/);   // the raw admin list, made into tones outside the store selector (React #185)
});
