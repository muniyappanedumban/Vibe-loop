import { test } from 'node:test'; import assert from 'node:assert/strict';
import { flip, inOrder, toNext, type Said } from '../src/shop/driverStarsRules.ts';
const all: Said[] = [{ key: 'calm', name: 'Drove calmly', good: true }, { key: 'late', name: 'Came late', good: false }];
test('the sentences that fit the stars come first', () => { assert.equal(inOrder(all, 5)[0].key, 'calm'); assert.equal(inOrder(all, 1)[0].key, 'late'); assert.equal(inOrder(all, 3), all); assert.equal(inOrder(all, 2).length, 2); });
test('a second tap takes a sentence away', () => { assert.deepEqual(flip(['calm'], 'late'), ['calm', 'late']); assert.deepEqual(flip(['calm'], 'calm'), []); });
test('how many are missing for the next step', () => { const s = { stars: null, count: 0, by: {}, waiting: 2 }; assert.equal(toNext(s, 5), 3); assert.equal(toNext({ ...s, waiting: 0 }, 5), 5); });
