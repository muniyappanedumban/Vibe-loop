import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dayOf, endChoices, left, step, together } from '../src/lib/moodView.ts';
const m = (id: string, by: any, at: number) => ({ id, by, at, expiresAt: 0 });
test('one person\'s Moods play oldest first and never run into another person\'s', () => {
  const all = [m('c', 'me', 3), m('x', { id: 'u1' }, 2), m('a', 'me', 1)];
  assert.deepEqual(together(all, all[0]).map(x => x.id), ['a', 'c']);
  assert.equal(step(all, all[2], 1)?.id, 'c'); assert.equal(step(all, all[0], 1), null); assert.equal(step(all, all[2], -1), null);
  const alone = m('z', { id: 'u9' }, 5); assert.deepEqual(together(all, alone), [alone]);      // opened by a link: not in the list
});
test('what is left, the day, and the times to pick', () => {
  const h = 3600_000; assert.deepEqual(left(24 * h - 1, 0), { n: 23, unit: 'hours' }); assert.deepEqual(left(90_000, 0), { n: 1, unit: 'minutes' }); assert.equal(left(0, 0), null);
  const now = Date.UTC(2026, 0, 1, 4, 30);      // 10:00 in India: dayOf works in India time, and CI runs this file in Los Angeles time assert.equal(dayOf(now, now), 'today'); assert.equal(dayOf(now - 12 * h, now), 'yesterday'); assert.equal(dayOf(now - 60 * h, now), 'before');
  assert.deepEqual(endChoices(24, 0), [24, 12, 6, 1]); assert.deepEqual(endChoices(5, 24), [5, 1]);
});
test('the viewer asks before it deletes, and never twice', () => {
  const s = readFileSync('src/chat/screens/Mood.tsx', 'utf8'); assert.match(s, /onPress=\{\(\) => setSheet\('delete'\)\}/); assert.match(s, /if \(busy\.current\) return/);
  assert.equal(s.split('chat.deleteStatus(').length, 2);
});
