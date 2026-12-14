import test from 'node:test'; import assert from 'node:assert/strict';
import { addLine, callerWords, captions, extrasNow, mayReact } from '../src/lib/callExtras.ts';
const E = { friends: ['❤️'], work: ['👍'], class: ['✋'] };
test('admin off means off, whatever the person chose', () => { assert.deepEqual(extrasNow(null, { callSayName: true }), { chat: false, emoji: null, sayName: false, effects: false }); });
test('own choice: chat, emoji and effects on until turned off, the name only when turned on', () => {
  const c = { chat: true, emoji: E, sayName: true, effects: true };
  assert.deepEqual(extrasNow(c, {}), { chat: true, emoji: E, sayName: false, effects: true });
  assert.deepEqual(extrasNow(c, { callChat: false, callEmoji: false, callSayName: true, callEffects: false }), { chat: false, emoji: null, sayName: true, effects: false }); });
test('who is calling, in words', () => {
  assert.equal(callerWords({ name: 'Riya 🌸 Kapoor', media: 'video' }), 'Riya Kapoor is calling. Video call.');
  assert.equal(callerWords({ name: 'மீனா', media: 'audio' }), 'மீனா is calling. Voice call.');
  assert.equal(callerWords({ name: 'Riya', media: 'audio', group: 'Weekend Plan' }), 'Riya is calling. Group voice call.');
  assert.equal(callerWords({ name: 'Riya', media: 'audio', silent: true }), null); assert.equal(callerWords({ name: 'Riya', media: 'audio', hidden: true }), null); });
test('small text: not my own, two at most, gone after six seconds', () => {
  const l = [{ id: 1, who: 'A', text: 'a', at: 0 }, { id: 2, who: 'B', text: 'b', at: 5000 }, { id: 3, who: 'You', text: 'c', at: 5000, mine: true }, { id: 4, who: 'C', text: 'd', at: 5500 }];
  assert.deepEqual(captions(l, 7000).map(x => x.id), [2, 4]); assert.deepEqual(captions(l, 12000), []); });
test('limits', () => { let t: number[] | null = []; for (let i = 0; i < 4; i++) t = mayReact(t!, 100); assert.equal(mayReact(t!, 100), null); assert.equal(mayReact(t!, 1200)!.length, 1);
  let l: any[] = []; for (let i = 0; i < 60; i++) l = addLine(l, { id: i, who: '', text: '' }); assert.equal(l.length, 50); });
