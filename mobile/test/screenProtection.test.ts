// R44 #3: the app follows the server's modes, shows the honest limits, and never claims to block while the native module isn't in the build.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { canToggle, nativeBlockAvailable, NOT_IN_BUILD } from '../src/lib/screenProtection.ts';
test('ON needs the admin offer; OFF is always allowed (f377791f)', () => {
  const off = { offered: false, mine: true, inForce: false }, on = { offered: true, mine: false, inForce: false };
  assert.equal(canToggle(on, true), true); assert.equal(canToggle(off, true), false); assert.equal(canToggle(off, false), true); assert.equal(canToggle(on, false), true);
});
test('blocking is claimed only on Android with the module, and only when the server says on (admin AND person)', async () => {
  const { shouldBlock } = await import('../src/lib/screenProtection.ts');
  assert.equal(nativeBlockAvailable('ios'), false); assert.equal(nativeBlockAvailable('web'), false);
  const p: any = { hush: { offered: true, mine: true, inForce: true }, glow: { offered: false, mine: true, inForce: false }, limits: {} };
  assert.equal(shouldBlock(p, 'hush', 'android', true), true); assert.equal(shouldBlock(p, 'glow', 'android', true), false);
  assert.equal(shouldBlock(p, 'hush', 'ios', true), false); assert.equal(shouldBlock(p, 'hush', 'android', false), false); assert.equal(shouldBlock(null, 'hush', 'android', true), false);
  const pkg = JSON.parse(fs.readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  assert.match(pkg.dependencies?.['expo-screen-capture'] ?? '', /^~58\./);   // owner yes (R46/R47), added by vibeloop1 8dcc15a3
  assert.match(NOT_IN_BUILD, /can’t block screenshots yet/);
});
test('the guard is on the Hush chat room and on private Glow posts, and is released when they close', () => {
  const g = fs.readFileSync(new URL('../src/lib/useScreenGuard.ts', import.meta.url), 'utf8');
  assert.match(g, /preventScreenCaptureAsync\(tag\)/); assert.match(g, /allowScreenCaptureAsync\(tag\)/);
  assert.match(fs.readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), /useScreenGuard\('hush'\)/);
  assert.match(fs.readFileSync(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8'), /useScreenGuard\('glow', [^\n]*audience !== 'public'\)/);
});
test('uses the server contract and the entry rows exist', () => {
  const s = fs.readFileSync(new URL('../src/screens/ScreenProtection.tsx', import.meta.url), 'utf8');
  for (const k of ["'/me/screen-protection'", "'/me/hush-settings', { blockScreenshots: on }", "'PUT', '/me/screen-protection', { glow: on }"]) assert.ok(s.includes(k), k);
  assert.match(fs.readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8'), /go\('ScreenProtection'\)/);
});
test('owner spec: the switch shows only when the admin allows a choice; otherwise a clear VibeLoop state (and the same for disappearing messages)', () => {
  const s = fs.readFileSync(new URL('../src/screens/ScreenProtection.tsx', import.meta.url), 'utf8');
  assert.match(s, /right=\{p\[side\]\.offered \? <Toggle/); assert.match(s, /'Turned off by VibeLoop'/);
  for (const f of ['../src/chat/screens/Chats.tsx', '../src/chat/screens/HushSettings.tsx']) assert.match(fs.readFileSync(new URL(f, import.meta.url), 'utf8'), /Disappearing messages are turned off by VibeLoop\./, f);
});
