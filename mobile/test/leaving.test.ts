// R72 Leaving: OFF runs the action at once; ON marks, waits, acts, unmarks; a failed action still unmarks (the row comes back).
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { leaveStep, LEAVE_MS } from '../src/lib/leaveRule';
test('off: the action runs at once, nothing is marked', async () => {
  const log: string[] = []; await leaveStep(false, 'r1', () => log.push('act'), (id, g) => log.push(`${id}:${g}`), () => log.push('wait'));
  assert.deepEqual(log, ['act']);
});
test('on: marked, waits LEAVE_MS, then acts and unmarks', async () => {
  const log: string[] = []; let ms = 0;
  await leaveStep(true, 'r1', () => log.push('act'), (id, g) => log.push(`${id}:${g}`), (f, m) => { ms = m; log.push('wait'); f(); });
  assert.deepEqual(log, ['r1:true', 'wait', 'act', 'r1:false']); assert.equal(ms, LEAVE_MS);
});
test('on: a failing action still brings the row back', async () => {
  const log: string[] = [];
  await leaveStep(true, 'r1', () => { throw new Error('no'); }, (id, g) => log.push(`${id}:${g}`), (f) => f());
  assert.deepEqual(log, ['r1:true', 'r1:false']);
});
