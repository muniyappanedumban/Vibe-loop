import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FIRST_MOODS, moodFor, moodLabel, moodList } from '../src/lib/moodList.ts';
import { pictureFor } from '../src/lib/vibemojiPicture.ts';
test('moods: an older server keeps the five; staff\'s list in its order; all off is none; a broken entry is left out', () => {
  assert.equal(moodList(undefined), FIRST_MOODS); assert.deepEqual(moodList([]), []);
  assert.deepEqual(moodList([{ key: 'Calm', label: 'At peace' }, { key: 'Happy' }, { label: 'x' }, null, { key: 'Calm' }]), [{ key: 'Calm', label: 'At peace' }, { key: 'Happy', label: 'Happy' }]);
});
test('what is saved: the chosen mood while it is offered, else the first; none offered: none; an old Drop keeps its word', () => {
  const l = moodList([{ key: 'Calm', label: 'At peace' }]); assert.equal(moodFor(l, 'Calm'), 'Calm'); assert.equal(moodFor(l, 'Happy'), 'Calm'); assert.equal(moodFor([], 'Happy'), ''); assert.equal(moodLabel(l, 'Calm'), 'At peace'); assert.equal(moodLabel(l, 'Funny'), 'Funny');
});
test('VibeMoji pictures: only our own media, only for that number, and nothing that may move under Reduce Motion', () => {
  const p = { 7: '/media/a.png', 8: '/media/b.gif', 9: 'https://elsewhere.example/x.png' };
  assert.equal(pictureFor(p, 7, true), '/media/a.png'); assert.equal(pictureFor(p, 8, false), '/media/b.gif'); assert.equal(pictureFor(p, 8, true), null); assert.equal(pictureFor(p, 9, false), null); assert.equal(pictureFor(p, 1, false), null); assert.equal(pictureFor(undefined, 7, false), null);
  const s = readFileSync('src/components/VibeMoji.tsx', 'utf8'); assert.match(s, /useReduceMotion\(\)/); assert.match(s, /onError/);
});
