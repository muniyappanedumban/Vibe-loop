// v9 J16: an open app takes up the admin's switch changes without a restart, and without every phone asking at once.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { due, startConfigRefresh, waitMs } from '../src/lib/configRefresh.ts';
const src = (p: string) => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
test('the waits are spread out', () => { assert.equal(waitMs(10, 0), 480_000); assert.equal(waitMs(10, 1), 720_000); assert.equal(waitMs(0, 0.5), 3_600_000); });
test('only while the app is open, not right after another read, and never at 0', () => {
  assert.equal(due(10, true, Infinity), true); assert.equal(due(10, false, Infinity), false); assert.equal(due(10, true, 60_000), false); assert.equal(due(0, true, Infinity), false);
});
test('it keeps going, follows a changed setting, and stops', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] }); let minutes = 10, open = true, loads = 0;
  const stop = startConfigRefresh({ minutes: () => minutes, open: () => open, ageMs: () => Infinity, load: () => { loads++; } });
  const pass = () => t.mock.timers.tick(4_320_000);
  pass(); assert.ok(loads >= 1); open = false; let n = loads; pass(); pass(); assert.equal(loads, n);
  open = true; minutes = 0; pass(); pass(); assert.equal(loads, n); minutes = 10; pass(); pass(); assert.ok(loads > n); n = loads; stop(); pass(); pass(); assert.equal(loads, n);
});
test('wired in App, with the admin setting', () => {
  assert.match(src('App.tsx'), /startConfigRefresh\(\{ minutes: \(\) => limit\('configRefreshMin', REFRESH_MIN\)/); assert.match(src('../backend/app/user_app.py'), /_s\("limits\.configRefreshMin", [^\n]*"int", 60, True/);
});
