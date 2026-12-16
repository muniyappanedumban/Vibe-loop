import test from 'node:test'; import assert from 'node:assert/strict';
import { busyWait } from '../src/lib/busyWait.ts';
const busy = { detail: 'LoopVib is busy', code: 'busy', retryIn: 2 };
test('a read asks again twice, later each time, spread by chance', () => {
  assert.equal(busyWait('GET', 503, busy, 0, 0), 1500); assert.equal(busyWait('GET', 503, busy, 0, 1), 3000);
  assert.equal(busyWait('GET', 503, busy, 1, 0), 3000); assert.equal(busyWait('GET', 503, busy, 2, 0), null); });
test('a write, maintenance and other answers are left as they are', () => {
  assert.equal(busyWait('POST', 503, busy, 0), null); assert.equal(busyWait('GET', 503, { detail: 'Down for maintenance' }, 0), null); assert.equal(busyWait('GET', 500, busy, 0), null); });
test('a strange waiting time is kept in bounds', () => { assert.equal(busyWait('GET', 503, { ...busy, retryIn: 900 }, 0, 0), 7500); assert.equal(busyWait('GET', 503, { ...busy, retryIn: 'x' }, 0, 0), 1500); });
