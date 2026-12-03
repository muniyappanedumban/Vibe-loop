import { test } from 'node:test'; import assert from 'node:assert/strict';
import { busiest, ownsLoop, reportText } from '../src/lib/loopTools';
test('busiest hours: most first, never an empty hour', () => {
  assert.deepEqual(busiest(['Mon', 'Tue'], [[0, 2, 0], [5, 0, 1]]), [{ day: 'Tue', hour: 0, n: 5 }, { day: 'Mon', hour: 1, n: 2 }, { day: 'Tue', hour: 2, n: 1 }]);
  assert.deepEqual(busiest(['Mon'], [[0, 0]]), []);
});
test('what is shared holds counts only, no note and no name', () => {
  const r = { loop: { title: 'Chai', members: 4 }, score: null, versions: { A: { score: 70, reactions: { share: 3 } }, B: { score: null, reactions: {} } }, exits: {}, comments: [{ text: 'secret note', by: 'Asha' }] };
  assert.equal(reportText(r, k => k.toUpperCase()), 'Chai: 4 members, no score yet\nVersion A: score 70 (SHARE 3)\nVersion B: no score yet');
});
test('the creator is not a member; nobody signed in owns nothing', () => {
  assert.equal(ownsLoop({ members: [{ id: 'a' }] }, 'b'), true); assert.equal(ownsLoop({ members: [{ id: 'a' }] }, 'a'), false); assert.equal(ownsLoop({ members: [] }, null), false);
});
