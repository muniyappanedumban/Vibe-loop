import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { nowRinging, ringLeft } from '../src/shop/ringRules';
import { CHANNELS } from '../src/lib/pushChannels';
const { _test } = createRequire(import.meta.url)('../plugins/withOrderRing.js');
const kt = readFileSync(new URL('../plugins/orderRing/VlRing.kt', import.meta.url), 'utf8');

test('the ring that ends first is shown, an ended one never', () => {
  const r = (id: string, until: number) => ({ id, what: 'job' as const, route: 'DriverWork', params: {}, until });
  assert.equal(nowRinging([r('a', 900), r('b', 500), r('c', 99)], 100)?.id, 'b'); assert.equal(nowRinging([r('a', 100)], 100), null); assert.equal(ringLeft(r('a', 65_000), 0), '1:05');
});
test('Android: permission, service and pages are added once, and only the app can open them', () => {
  const m = { manifest: { application: [{}] } } as any; _test.manifest(m); _test.manifest(m); const a = m.manifest.application[0];
  assert.equal(a.service.length, 1); assert.equal(a.activity.length, 2); assert.ok([...a.service, ...a.activity].every((x: any) => x.$['android:exported'] === 'false')); assert.ok(m.manifest['uses-permission'].some((p: any) => p.$['android:name'].endsWith('USE_FULL_SCREEN_INTENT')));
  assert.match(_test.inPackage(kt, 'app.loopvib.mobile.staging'), /^package app\.loopvib\.mobile\.staging/); const once = _test.register('super.onCreate()\n'); assert.equal(_test.register(once), once);
});
test('one channel name in the app, the phone part and the sound', () => { const c = CHANNELS.find(x => x.id === 'orders_ring') as any; assert.ok(c && c.ring); assert.match(kt, /CHANNEL = "orders_ring"/); assert.ok(readFileSync(new URL('../app.json', import.meta.url), 'utf8').includes('./assets/sounds/ring.wav')); });
test('a call rings on a channel of its own, says no name on a locked screen, and only while callRinging is on', () => {
  assert.ok((CHANNELS.find(x => x.id === 'calls_ring') as any)?.ring); assert.match(kt, /CALLS = "calls_ring"/); assert.match(kt, /"call_invite" -> "Somebody is calling you"/); assert.match(readFileSync(new URL('../../backend/app/push.py', import.meta.url), 'utf8'), /CALL_RING = "calls_ring"/);
  const app = readFileSync(new URL('../src/shop/Ring.tsx', import.meta.url), 'utf8'); assert.match(app, /features\.calls === true && x\.cfg\.features\.callRinging === true/); assert.match(app, /useConfig\(calls\) \|\| orders/); assert.match(app, /r\?\.what === 'call' \? undefined/);      // never read aloud as an order
});
