import test from 'node:test'; import assert from 'node:assert/strict';
import { addLink, findSeen, handsFreeChoices, outOfStep, quizBody, quizMark, readLinks, sizeText, songAt, sumSize } from '../src/lib/moreParts.ts';
test('a song is at the same second on two phones with different clocks', () => {
  const v = { on: true, now: 100_000, pos: 5000, at: 90_000, playing: true }; assert.equal(songAt(v, 100_000, 0), 15); assert.equal(songAt(v, 40_000, 60_000), 15);
  assert.equal(songAt({ ...v, playing: false }, 100_000, 0), 5); assert.ok(outOfStep(10, 12) && !outOfStep(10, 10.6)); });
test('who saw my story: by name, answered, new', () => {
  const l = [{ user: { id: 'a', name: 'Asha', handle: '@asha' }, viewedAt: 10, replied: true }, { user: { id: 'b', name: 'Ben', handle: '@ben' }, viewedAt: 30 }];
  assert.deepEqual(findSeen(l, '@ash', 'all', 0).map(x => x.user.id), ['a']); assert.deepEqual(findSeen(l, '', 'replied', 0).map(x => x.user.id), ['a']); assert.deepEqual(findSeen(l, '', 'new', 20).map(x => x.user.id), ['b']); });
test('hands-free stays inside the admin\'s longest time; sizes are said plainly', () => {
  assert.deepEqual(handsFreeChoices(30), [10, 20, 30]); assert.deepEqual(handsFreeChoices(5), [5]); assert.equal(sizeText(2_097_152), '2.0 MB'); assert.equal(sumSize([{ id: 'a', attachment: { size: 5 } }, { id: 'b', attachment: { size: 7 } }], ['b']), 7); });
test('links: newest first, each once, old ones go; a quiz names its right answer by place', () => {
  const now = 100 * 86_400_000; const l = addLink(addLink([{ url: 'https://a.in/', at: now - 5 }], 'https://b.in/', now - 1), 'https://a.in/', now); assert.deepEqual(l.map(x => x.url), ['https://a.in/', 'https://b.in/']);
  assert.deepEqual(readLinks(JSON.stringify([...l, { url: 'https://old.in/', at: 1 }, { url: 'javascript:x', at: now }]), now).length, 2); assert.deepEqual(readLinks('nonsense', now), []);
  assert.deepEqual(quizBody(['Idli', 'Dosa'], 'Dosa', ' Crisp '), { right: 1, why: 'Crisp' }); assert.deepEqual(quizBody(['Idli', 'Dosa'], 'Vada', ''), {});
  const p = { quiz: true, right: 1, myVote: 0 }; assert.equal(quizMark(p, 1), 'right'); assert.equal(quizMark(p, 0), 'wrong'); assert.equal(quizMark({ quiz: true, myVote: null }, 1), null); });
