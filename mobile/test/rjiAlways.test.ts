import test from 'node:test'; import assert from 'node:assert/strict';
import { canRun, isWake, WAKE } from '../src/lib/rjiAlways';
import { createRequire } from 'node:module'; const plug = createRequire(import.meta.url)('../plugins/withRajiAlways.js')._test;
test('always listening runs only with both switches, Android, a model and battery', () => {
  const ok = { admin: true, mine: true, os: 'android', modelDir: '/m', battery: 0.8 };
  assert.equal(canRun(ok), true);
  for (const k of ['admin', 'mine'] as const) assert.equal(canRun({ ...ok, [k]: false }), false);
  assert.equal(canRun({ ...ok, os: 'ios' }), false); assert.equal(canRun({ ...ok, modelDir: null }), false); assert.equal(canRun({ ...ok, battery: 0.1 }), false);
});
test('wake words', () => { assert.ok(isWake('hello raji')); assert.ok(isWake('ok hey raji please')); assert.ok(!isWake('hello rajesh')); assert.ok(WAKE.includes('[unk]')); });
test('manifest gets mic permissions and a microphone foreground service', () => {
  const m = plug.apply({ manifest: { $: {}, application: [{ $: {} }] } });
  for (const p of plug.PERMS) assert.ok(m.manifest['uses-permission'].some((x: any) => x.$['android:name'] === p));
  const s = m.manifest.application[0].service.find((x: any) => x.$['android:name'] === plug.SERVICE); assert.equal(s.$['android:foregroundServiceType'], 'microphone');
  assert.equal(plug.apply(m).manifest['uses-permission'].length, plug.PERMS.length);
});
