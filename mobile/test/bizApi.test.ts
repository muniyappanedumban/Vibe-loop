import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ordered, stateLine } from '../src/lib/bizApi.ts';

const t = (_k: string, d: string) => d;
test('each business says when and where the yes or stop was given', () => {
  const at = Date.UTC(2026, 11, 10, 6);
  assert.equal(stateLine({ org: 'a', name: 'A', state: 'yes', source: 'page', at }, t), 'Allowed 10 Dec, on their page');
  assert.equal(stateLine({ org: 'a', name: 'A', state: 'stop', source: 'chat', at }, t), 'Stopped 10 Dec, in the chat');
});
test('allowed businesses come first, newest first', () => {
  const l = ordered([{ org: 'a', name: 'A', state: 'stop', source: 'chat', at: 3 }, { org: 'b', name: 'B', state: 'yes', source: 'chat', at: 1 }, { org: 'c', name: 'C', state: 'yes', source: 'page', at: 2 }]);
  assert.deepEqual(l.map(x => x.org), ['c', 'b', 'a']);
});
