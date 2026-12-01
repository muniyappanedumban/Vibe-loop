// R44 #3: the app follows the server's modes, shows the honest limits, and never claims to block while the native module isn't in the build.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { canToggle, nativeBlockAvailable, NOT_IN_BUILD } from '../src/lib/screenProtection.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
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
  const pkg = JSON.parse(__RFS(new URL('../package.json', import.meta.url), 'utf8'));
  assert.match(pkg.dependencies?.['expo-screen-capture'] ?? '', /^~58\./);   // owner yes (R46/R47), added by vibeloop1 8dcc15a3
  assert.match(NOT_IN_BUILD, /can’t block screenshots yet/);
});
test('the guard is on the Hush chat room and on private Glow posts, and is released when they close', () => {
  const g = __RFS(new URL('../src/lib/useScreenGuard.ts', import.meta.url), 'utf8');
  assert.match(g, /preventScreenCaptureAsync\(tag\)/); assert.match(g, /allowScreenCaptureAsync\(tag\)/);
  assert.match(__RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), /useScreenGuard\('hush', true, route\?\.params\?\.id\)/);
  assert.match(__RFS(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8'), /useScreenGuard\('glow', [^\n]*audience !== 'public'\)/);
});
test('uses the server contract and the entry rows exist', () => {
  const s = __RFS(new URL('../src/screens/ScreenProtection.tsx', import.meta.url), 'utf8');
  for (const k of ["'/me/screen-protection'", "'/me/hush-settings', { blockScreenshots: on }", "'PUT', '/me/screen-protection', { glow: on }"]) assert.ok(s.includes(k), k);
  assert.match(__RFS(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8'), /go\('ScreenProtection'\)/);
});
test('owner spec: the switch shows only when the admin allows a choice; otherwise a clear VibeLoop state (and the same for disappearing messages)', () => {
  const s = __RFS(new URL('../src/screens/ScreenProtection.tsx', import.meta.url), 'utf8');
  assert.match(s, /right=\{p\[side\]\.offered \? <Toggle/); assert.match(s, /'Turned off by VibeLoop'/);
  for (const f of ['../src/chat/screens/Chats.tsx', '../src/chat/screens/HushSettings.tsx']) assert.match(__RFS(new URL(f, import.meta.url), 'utf8'), /Disappearing messages are turned off by VibeLoop\./, f);
});
test('iPhone: detection only, when admin AND person are on; one notice per burst; the words say detected, never blocked', async () => {
  const { shouldDetect, throttle } = await import('../src/lib/screenProtection.ts');
  const on: any = { hush: { offered: true, mine: true, inForce: true }, glow: { offered: true, mine: false, inForce: false }, limits: {} };
  assert.equal(shouldDetect(on, 'hush', 'ios', true), true); assert.equal(shouldDetect(on, 'hush', 'android', true), false);
  assert.equal(shouldDetect(on, 'glow', 'ios', true), false); assert.equal(shouldDetect(on, 'hush', 'ios', false), false); assert.equal(shouldDetect(null, 'hush', 'ios', true), false);
  let t = 0; const once = throttle(10_000, () => t); const sent: number[] = [];
  const mod = { listeners: [] as (() => void)[], addScreenshotListener(f: () => void) { this.listeners.push(f); return { remove() {} }; } };   // the module, mocked
  mod.addScreenshotListener(() => { if (once()) sent.push(t); });
  for (const at of [0, 2000, 9000, 10_500, 11_000]) { t = at; mod.listeners.forEach(f => f()); }
  assert.deepEqual(sent, [0, 10_500]);
  const g = __RFS(new URL('../src/lib/useScreenGuard.ts', import.meta.url), 'utf8');
  assert.match(g, /POST', `\/conv\/\$\{convId\}\/screenshot`/); assert.doesNotMatch(g, /blocked/i.source ? /screenshot was blocked/i : /x^/);
});
test('each protected screen has its own key, and the cached answer belongs to one account (vibeloop3)', () => {
  const g = __RFS(new URL('../src/lib/useScreenGuard.ts', import.meta.url), 'utf8');
  assert.match(g, /const tag = `vl-\$\{side\}-\$\{\+\+seq\}`/); assert.match(g, /cached\.who !== who/);
});
test('R44 #4 chat privacy: the server offers it and its options; its words are shown as given; a kept timer is said not to apply while VibeLoop has it off', () => {
  const c = __RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  assert.match(c, /const fadeOffered = c\.privacy \? c\.privacy\.offered : fadeOn/); assert.match(c, /\[null, \.\.\.fadeOptions\]/);
  assert.match(c, /c\.privacy\?\.inForce && c\.privacy\.words \? <Text[^>]*>\{c\.privacy\.words\}/); assert.match(c, /don’t disappear while VibeLoop has this turned off/);
});
test('a kept timer can always be turned off, even while VibeLoop has it off (vibeloop2)', () => { const c = __RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'); assert.match(c, /!fadeOffered && c\.fadeSec != null \? <View[^\n]*patch\(\{ fadeSec: null \}/); });
