import test from 'node:test';
import assert from 'node:assert/strict';
import { brainNodes, realDna } from '../src/lib/brainNodes';
test('only real things become nodes, best first', () => {
  assert.deepEqual(brainNodes([], [], []), []);
  const l = (id: string, sc: number | null) => ({ l: { id, title: id }, sc });
  const n = brainNodes([l('a', 40), l('b', null), l('c', 90)], [{ id: 'p1', text: '', engagement: 1 }, { id: 'p2', text: 'x', engagement: 0 }], [{ id: 'u1', name: 'Asha', handle: '@asha', strength: 4 }, { name: 'No id', handle: '@x', strength: 1 }]);
  assert.deepEqual(n.map(x => x.id), ['c', 'a', 'p1', 'u1']); assert.equal(n[2].sub, '1 response');
});
test('the starting values of a new Loop are not shown as its DNA', () => {
  assert.equal(realDna({ mood: 'New', energy: 50, depth: 50, pace: 50 }), false); assert.equal(realDna({ mood: 'Calm', energy: 50, depth: 50, pace: 50 }), true);
});
