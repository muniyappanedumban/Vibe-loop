import test from 'node:test';
import assert from 'node:assert/strict';
import { aboutVideo, chatSoFar } from '../src/lib/partyRaji';
const s = (userId: string, name: string, text: string) => ({ id: text, userId, name, text, at: 1 });
test('RAJI says only what is on the page', () => {
  assert.equal(aboutVideo({ title: 'Night train', next: [1] }, 65, 3), 'You are watching “Night train”, 1:05 in. 3 people are in this party. 1 more in Up next.');
  assert.equal(chatSoFar([], 'a'), 'Nobody has written anything yet.');
  assert.equal(chatSoFar([s('b', 'Meena', 'Next one?'), s('a', 'Riya', 'Yes')], 'a'), '2 messages, from Meena, you. Meena asked: “Next one?” The last one, from you: “Yes”');
  assert.equal(chatSoFar([s('b', 'Meena', 'Next one?')], 'a'), '1 message, from Meena. Meena asked: “Next one?”');
});
