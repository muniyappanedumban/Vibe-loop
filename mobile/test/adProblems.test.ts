import { test } from 'node:test'; import assert from 'node:assert/strict';
import { adProblems } from '../src/lib/adProblems';

test('only real states make a card', () => {
  assert.deepEqual(adProblems({ status: 'active', budget: 1000, spent: 1000, impressions: 40 }), ['budget']);
  assert.deepEqual(adProblems({ status: 'draft', budget: 1000, spent: 1000, impressions: 0 }), []);
  assert.deepEqual(adProblems({ status: 'paused', budget: 1000, spent: 10, impressions: 5, state: { key: 'held', by: 'money' } }), ['money']);
  assert.deepEqual(adProblems({ status: 'paused', budget: 1000, spent: 10, impressions: 5, reviewNote: 'Paused: not enough wallet balance' }), ['money']);
  assert.deepEqual(adProblems({ status: 'paused', budget: 1000, spent: 10, impressions: 5, state: { key: 'held', by: 'you' } }), []);
  assert.deepEqual(adProblems({ status: 'active', budget: 1000, spent: 10, impressions: null }), ['numbers']);
  assert.deepEqual(adProblems({ status: 'pending', budget: 1000, spent: 0, impressions: null }), []);
});
