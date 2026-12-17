import test from 'node:test'; import assert from 'node:assert/strict';
import { canRun, isWake, WAKE, mayFetch } from '../src/lib/rjiAlways';
import { createRequire } from 'node:module'; const plug = createRequire(import.meta.url)('../plugins/withRajiAlways.js')._test;
test('always listening runs only with both switches, Android, a model and battery', () => {
  const ok = { admin: true, mine: true, os: 'android', modelDir: '/m', battery: 0.8 };
  assert.equal(canRun(ok), true);
  for (const k of ['admin', 'mine'] as const) assert.equal(canRun({ ...ok, [k]: false }), false);
  assert.equal(canRun({ ...ok, os: 'ios' }), false); assert.equal(canRun({ ...ok, modelDir: null }), false); assert.equal(canRun({ ...ok, battery: 0.1 }), false);
});
test('wake words', () => { assert.ok(isWake('hello raji')); assert.ok(isWake('ok hey raji please')); assert.ok(isWake('hello raj')); assert.ok(!isWake('hello')); assert.ok(!isWake('raj')); assert.ok(!WAKE.some(w => /raji/.test(w))); assert.ok(!isWake('hello rajesh')); assert.ok(WAKE.includes('[unk]')); });
test('manifest gets mic permissions and a microphone foreground service', () => {
  const m = plug.apply({ manifest: { $: {}, application: [{ $: {} }] } });
  for (const p of plug.PERMS) assert.ok(m.manifest['uses-permission'].some((x: any) => x.$['android:name'] === p));
  const s = m.manifest.application[0].service.find((x: any) => x.$['android:name'] === plug.SERVICE); assert.equal(s.$['android:foregroundServiceType'], 'microphone');
  assert.equal(plug.apply(m).manifest['uses-permission'].length, plug.PERMS.length);
});

test('mayFetch follows the admin rules: quiet needs charging, cellular only when allowed, a tap skips charging', () => {
  const f = { quiet: true, cellular: false, userButton: true };
  assert.equal(mayFetch(f, { type: 'wifi', isConnected: true }, true), true);
  assert.equal(mayFetch(f, { type: 'wifi', isConnected: true }, false), false);
  assert.equal(mayFetch(f, { type: 'cellular', isConnected: true }, true), false);
  assert.equal(mayFetch({ ...f, cellular: true }, { type: 'cellular', isConnected: true }, true), true);
  assert.equal(mayFetch(f, { type: 'wifi', isConnected: true }, false, true), true);
  assert.equal(mayFetch({ ...f, userButton: false }, { type: 'wifi', isConnected: true }, false, true), false);
  assert.equal(mayFetch({ ...f, quiet: false }, { type: 'wifi', isConnected: true }, true), false);
  assert.equal(mayFetch(f, { type: 'none', isConnected: false }, true), false);
});

test('leaving the account stops the all-day listener and forgets the last notification (a shared phone)', () => {
  const read = (p: string) => createRequire(import.meta.url)('node:fs').readFileSync(new URL('../src/' + p, import.meta.url), 'utf8') as string;
  assert.match(read('lib/rjiAlways.ts'), /onLeave\(\(\) => \{ if \(running\) stopAlways\(\); \}\)/);
  assert.match(read('lib/push.ts'), /onLeave\(\(\) => \{ lastWhy = null; \}\)/);
});
