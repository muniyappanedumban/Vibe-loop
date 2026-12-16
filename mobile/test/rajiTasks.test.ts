import test from 'node:test';
import assert from 'node:assert/strict';
import { isTime, late, needs, ready, sorted, type Task } from '../src/lib/rajiTasks';
const t = (id: string, x: Partial<Task> = {}): Task => ({ id, trigger: 'at', dueAt: 100, action: 'remind', status: 'waiting', ...x });
test('late first, then priority, then time; finished ones last and newest first', () => {
  const ids = sorted([t('done1', { status: 'done', dueAt: 1 }), t('low', { priority: 'low', dueAt: 1 }), t('b', { dueAt: 60 }), t('a', { dueAt: 50 }), t('hi', { priority: 'high', dueAt: 900 }), t('late', { priority: 'low', deadline: 5 }), t('done2', { status: 'expired', dueAt: 9 })], 10).map(x => x.id);
  assert.deepEqual(ids, ['late', 'hi', 'a', 'b', 'low', 'done2', 'done1']);
});
test('a finished task is never late', () => { assert.equal(late(t('x', { deadline: 1, status: 'done' }), 5), false); assert.equal(late(t('x', { deadline: 9 }), 5), false); });
test('what must be filled in, and only that', () => {
  assert.equal(needs('followers'), null); assert.equal(ready('followers', null, '100'), true); assert.equal(ready('stock', null, '5'), false); assert.equal(ready('stock', 'p', '5'), true); assert.equal(ready('likes', 'p', '1.5'), false); assert.equal(ready('likes', 'p', ''), false);
  assert.equal(isTime('22:00'), true); assert.equal(isTime('24:00'), false); assert.equal(isTime('7:00'), false);
});
