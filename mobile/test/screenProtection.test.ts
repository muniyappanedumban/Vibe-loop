// R44 #3: the app follows the server's modes, shows the honest limits, and never claims to block while the native module isn't in the build.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { canToggle, nativeBlockAvailable, NOT_IN_BUILD } from '../src/lib/screenProtection.ts';
test('only "optional" lets a person turn it on; off is allowed unless "always"', () => {
  assert.equal(canToggle('optional', false), true); assert.equal(canToggle('off', false), false); assert.equal(canToggle('always', true), false);
  assert.equal(canToggle('off', true), true);
});
test('this build says it cannot block yet (expo-screen-capture not installed)', () => {
  assert.equal(nativeBlockAvailable(), false); assert.match(NOT_IN_BUILD, /can’t block screenshots yet/);
  const pkg = JSON.parse(fs.readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  assert.equal(pkg.dependencies?.['expo-screen-capture'], undefined);
});
test('uses the server contract and the entry rows exist', () => {
  const s = fs.readFileSync(new URL('../src/screens/ScreenProtection.tsx', import.meta.url), 'utf8');
  for (const k of ["'/me/screen-protection'", "'/me/hush-settings', { blockScreenshots: on }", "'PUT', '/me/screen-protection', { glow: on }"]) assert.ok(s.includes(k), k);
  assert.match(fs.readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8'), /go\('ScreenProtection'\)/);
});
test('owner spec: the switch shows only when the admin allows a choice; otherwise a clear VibeLoop state (and the same for disappearing messages)', () => {
  const s = fs.readFileSync(new URL('../src/screens/ScreenProtection.tsx', import.meta.url), 'utf8');
  assert.match(s, /right=\{p\.modes\[side\] === 'optional' \? <Toggle/); assert.match(s, /'Turned off by VibeLoop'/); assert.match(s, /'Always on · set by VibeLoop'/);
  for (const f of ['../src/chat/screens/Chats.tsx', '../src/chat/screens/HushSettings.tsx']) assert.match(fs.readFileSync(new URL(f, import.meta.url), 'utf8'), /Disappearing messages are turned off by VibeLoop\./, f);
});
