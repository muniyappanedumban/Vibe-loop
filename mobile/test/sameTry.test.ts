import test from 'node:test';
import assert from 'node:assert/strict';
import { sameTry } from '../src/ads/sameTry.ts';

test('the same words sent again carry the same key; changed words a new one', () => {
  const t = sameTry(); const a = t({ name: 'Tea', startAt: 1 }, ['startAt']), b = t({ name: 'Tea', startAt: 2 }, ['startAt']), c = t({ name: 'Coffee', startAt: 2 }, ['startAt']);
  assert.equal(a.key, b.key); assert.equal(b.startAt, 2); assert.notEqual(b.key, c.key);
  assert.match(a.key, /^[A-Za-z0-9_-]{8,60}$/);
  assert.match(sameTry(() => 0, () => 0)({ a: 1 }).key, /^[A-Za-z0-9_-]{8,60}$/);
});
