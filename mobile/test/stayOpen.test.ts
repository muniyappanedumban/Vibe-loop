// The app must not close by itself for one stray error, and must say why Android closed it last time.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { createRequire } from 'node:module';
import { stayOpen, exitLine, STAY } from '../src/lib/stayOpen.ts';
test('one stray error keeps the app open; an error at the start or a flood of them does not', () => {
  assert.equal(stayOpen(60_000, 0, []), true);
  assert.equal(stayOpen(1000, 0, []), false);
  const flood = Array.from({ length: STAY.most }, (_, i) => 59_000 + i);
  assert.equal(stayOpen(60_000, 0, flood), false);
  assert.equal(stayOpen(90_000, 0, flood), true);
});
test('only a close the person saw is told', () => {
  assert.match(exitLine({ reason: 5, status: 11, importance: 100, pssMb: 300, trace: 'libhwui.so' })!.message, /native code .*status 11, memory 300 MB/);
  assert.match(exitLine({ reason: 3, importance: 100 })!.message, /out of memory/);
  assert.match(exitLine({ reason: 13, importance: 100 }, 'realme RMX3741')!.message, /stopped by the phone .* on realme RMX3741$/);
  assert.match(exitLine({ reason: 1, importance: 100 })!.message, /ended itself .* MB\)$/);
  assert.equal(exitLine({ reason: 10, importance: 100 }), null);
  assert.equal(exitLine({ reason: 3, importance: 400 }), null);
  assert.equal(exitLine({ reason: 4 }), null); assert.equal(exitLine(null), null);
});
test('the Android part starts once, in the package of the build, beside the call blur', () => {
  const { register, inPackage } = createRequire(import.meta.url)('../plugins/withLastExit.js')._test;
  const a = register('  override fun onCreate() {\n    super.onCreate()\n  }'); assert.match(a, /super\.onCreate\(\)\n    VlLastExit\.begin\(this\)/); assert.equal(register(a), a);
  assert.match(inPackage(readFileSync(new URL('../plugins/lastExit/VlLastExit.kt', import.meta.url), 'utf8'), 'app.loopvib.mobile.staging'), /^package app\.loopvib\.mobile\.staging\n/);
  assert.match(readFileSync(new URL('../app.json', import.meta.url), 'utf8'), /withLastExit/);
});
test('the report is sent early and its file goes only after the server has it', () => {
  const c = readFileSync(new URL('../src/lib/crash.ts', import.meta.url), 'utf8'); const t = c.slice(c.indexOf('async function tellLastExit'));
  assert.match(c, /\[1200, 15_000\]/); assert.match(t, /if \(r\.ok \|\| r\.status === 422\) f\.delete\(\)/); assert.doesNotMatch(t, /deviceName/);
});
