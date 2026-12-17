import test from 'node:test';
import assert from 'node:assert/strict';
import { reachLine } from '../src/reachLine.ts';
test('reach is told in people, with a share only when somebody was offered it', () => {
  assert.equal(reachLine({ offered: 8, drawn: 6, seen: 2 }), 'Offered to 8 people. Shown on the screen of 6 (75%). Looked at by 2 (25%).');
  assert.equal(reachLine({ offered: 0, drawn: 0, seen: 0 }), 'Offered to 0 people. Shown on the screen of 0. Looked at by 0.');
  assert.ok(reachLine({ offered: 1, drawn: 1, seen: 1 }).startsWith('Offered to 1 person.'));
});
