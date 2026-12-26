import { test } from 'node:test';
import assert from 'node:assert/strict';
import { timesProblem, toMin, type KindRow } from '../src/supportKinds';
const row = (p: Partial<KindRow>): KindRow => ({ id: 'food', name: 'Food order', reply: null, solve: null, clock: 'hours', priority: null, who: null, higher: null, ...p });
test('hours typed, minutes kept, empty stays empty', () => { assert.equal(toMin('1.5'), 90); assert.equal(toMin(''), null); assert.equal(toMin('x'), null); });
test('times outside the limits are refused in words', () => {
  assert.equal(timesProblem([row({}), row({ reply: 30, solve: 240 })]), null);
  assert.match(timesProblem([row({ reply: 5 })])!, /reply time/); assert.match(timesProblem([row({ solve: 20000 })])!, /to solve/); assert.match(timesProblem([row({ reply: 60, solve: 30 })])!, /shorter/);
});
