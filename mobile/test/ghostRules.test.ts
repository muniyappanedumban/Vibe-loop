import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { clockHour, nextHour } from '../src/chat/ghostRules.ts';
test('hidden hours: round the clock, never from an hour to the same hour', () => {
  assert.deepEqual(nextHour({ start: 23, end: 7 }, 'start', 1), { start: 0, end: 7 }); assert.deepEqual(nextHour({ start: 0, end: 7 }, 'start', -1), { start: 23, end: 7 });
  assert.deepEqual(nextHour({ start: 6, end: 7 }, 'start', 1), { start: 8, end: 7 }); assert.deepEqual(nextHour({ start: 22, end: 23 }, 'end', -1), { start: 22, end: 21 });
  assert.deepEqual([0, 7, 12, 22].map(clockHour), ['12:00 AM', '7:00 AM', '12:00 PM', '10:00 PM']);
});
test('behind its switch; whoever has hours can always take them back', () => {
  const s = readFileSync(new URL('../src/chat/GhostHours.tsx', import.meta.url), 'utf8');
  assert.match(s, /ghostSchedule === true/); assert.match(s, /if \(!on && !at\) return null/); assert.match(readFileSync(new URL('../../backend/app/config_resolver.py', import.meta.url), 'utf8'), /\["ghostSchedule"\] = False/);
});
