import { test } from 'node:test'; import assert from 'node:assert/strict';
import { chipAbove, dayWords, firstUnread } from '../src/chat/roomMarks';
const D = (y: number, m: number, d: number, h = 12) => new Date(y, m, d, h).getTime();
test('a chip above the first message and at each new day only', () => {
  assert.equal(chipAbove(D(2026, 11, 5), undefined), true); assert.equal(chipAbove(D(2026, 11, 5, 9), D(2026, 11, 5, 8)), false);
  assert.equal(chipAbove(D(2026, 11, 5, 0), D(2026, 11, 4, 23)), true);
});
test('Today, Yesterday, then a date', () => {
  const now = D(2026, 11, 5, 18);
  assert.equal(dayWords(D(2026, 11, 5, 1), now, 'Today', 'Yesterday'), 'Today'); assert.equal(dayWords(D(2026, 11, 4), now, 'Today', 'Yesterday'), 'Yesterday');
  assert.ok(!/Today|Yesterday/.test(dayWords(D(2026, 10, 2), now, 'Today', 'Yesterday')));
});
test('the line goes above the first unread message from someone else', () => {
  const m = [{ id: 'a', from: 'u' }, { id: 'b', from: 'me' }, { id: 'c', from: 'u' }, { id: 'd', from: 'u' }];
  assert.equal(firstUnread(m, 0), null); assert.equal(firstUnread(m, 2), 'c'); assert.equal(firstUnread(m, 3), 'c'); assert.equal(firstUnread(m, 9), 'a');
});
