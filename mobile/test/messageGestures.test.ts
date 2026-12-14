import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gestureOn, heartable, tapper } from '../src/chat/messageGestures.ts';
import { BUBBLEMOJI, HEART_MOJI, bubbleSvg } from '../src/chat/bubblemoji.ts';

test('the heart is its own drawing and is not in the picker', () => { assert.match(bubbleSvg(HEART_MOJI), /#F0386B/); assert.ok(!BUBBLEMOJI.some(b => b.id === HEART_MOJI)); });
test('a double tap only adds: never on a removed, unsent or already answered message', () => {
  assert.equal(heartable({ kind: 'text', reactions: [{ by: 'u2' }] }), true); assert.equal(heartable({ kind: 'text', reactions: [{ by: 'me' }] }), false);
  for (const m of [{ kind: 'text', deleted: true }, { kind: 'text', pending: true }, { kind: 'system' }]) assert.equal(heartable(m), false);
});
test('off in the admin, or off for the person: no gesture', () => { assert.equal(gestureOn(true, undefined), true); assert.equal(gestureOn(true, false), false); assert.equal(gestureOn(undefined, true), false); });
test('two quick taps on one message: the heart, and the menu stays shut; one tap, or taps on two messages: the menu', () => {
  let t = 1000; const q = new Map<number, () => void>(); let n = 0; const log: string[] = [];
  const tap = tapper(f => { q.set(++n, f); return n; }, k => q.delete(k), () => t); const flush = () => { for (const f of [...q.values()]) f(); q.clear(); };
  const hit = (k: string) => tap(k, () => log.push('menu ' + k), () => log.push('heart ' + k));
  hit('a'); t += 150; hit('a'); flush(); assert.deepEqual(log, ['heart a']); log.length = 0;
  t += 50; hit('a'); flush(); assert.deepEqual(log, ['menu a']); log.length = 0;      // a third tap starts again
  t += 900; hit('a'); t += 100; hit('b'); flush(); assert.deepEqual(log, ['menu a', 'menu b']); log.length = 0;
  t += 900; hit('a'); t += 500; hit('a'); flush(); assert.deepEqual(log, ['menu a']);      // too slow for a double tap
});
test('the chat and the comments use them, behind their switches', () => {
  const chat = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), cm = readFileSync(new URL('../src/screens/Micro.tsx', import.meta.url), 'utf8');
  assert.match(chat, /gestureOn\(x\.cfg\.features\.chatDoubleTap/); assert.match(chat, /on=\{\(simple \|\| pullOn\) &&/); assert.match(cm, /chatPullReply/); assert.match(cm, /<SwipeToReply on=\{pullOn\}/);
});
