import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mentionAbove, mentionsMe } from '../src/lib/mentionJump';
const m = (id: string, text: string, from = 'u2') => ({ id, from, text });
test('a whole-word @handle from someone else, any case', () => {
  assert.equal(mentionsMe(m('a', 'hi @Riya!'), 'riya'), true);
  assert.equal(mentionsMe(m('a', 'hi @riyaz'), 'riya'), false);
  assert.equal(mentionsMe(m('a', 'mail x@riya'), 'riya'), false);
  assert.equal(mentionsMe(m('a', 'hi @riya', 'me'), 'riya'), false);
  assert.equal(mentionsMe({ ...m('a', 'hi @riya'), deleted: true }, 'riya'), false);
  assert.equal(mentionsMe(m('a', 'hi @r.i'), 'r.i'), true);
  assert.equal(mentionsMe(m('a', 'hi @rxi'), 'r.i'), false);
  assert.equal(mentionsMe(m('a', 'hi @riya'), ''), false);
  assert.equal(mentionsMe({ id: 'a', from: 'u2', text: '', plain: 'yo @riya' }, '@riya'), true);
});
test('the nearest mention fully above the screen; none when nothing is drawn or all are in view', () => {
  const msgs = [m('1', '@riya one'), m('2', 'x'), m('3', '@riya three'), m('4', '@riya four')];
  const boxes = { 1: { y: 0, h: 40 }, 2: { y: 40, h: 40 }, 3: { y: 80, h: 40 }, 4: { y: 400, h: 40 } };
  assert.equal(mentionAbove(msgs, boxes, 130, 'riya'), '3');
  assert.equal(mentionAbove(msgs, boxes, 100, 'riya'), '1');
  assert.equal(mentionAbove(msgs, boxes, 10, 'riya'), null);
  assert.equal(mentionAbove(msgs, {}, 999, 'riya'), null);
});
