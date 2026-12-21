import { test } from 'node:test';
import assert from 'node:assert/strict';
test('sunset look: India sun times are sane in December and June', async () => {
  const { sunTimes } = await import('../src/theme/sunTimes');
  const toM = (s: string) => +s.slice(0, 2) * 60 + +s.slice(3);
  const dec = sunTimes(new Date(Date.UTC(2026, 11, 21, 6)), 22, 79), jun = sunTimes(new Date(Date.UTC(2026, 5, 21, 6)), 22, 79);
  assert.ok(toM(dec.set) < toM(jun.set) && toM(dec.rise) > toM(jun.rise));
  assert.match(dec.rise, /^\d\d:\d\d$/);
});
