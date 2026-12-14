import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { callCounter } from '../src/lib/quietRules';
import { placeOf, nearScreen, atMost, close } from '../src/lib/nearScreen';
test('on screen, close to it, far away', () => {
  assert.equal(placeOf(undefined, 0, 800), 'far');
  assert.equal(placeOf({ y: 700, h: 500 }, 0, 800), 'here');
  assert.equal(placeOf({ y: 900, h: 500 }, 0, 800), 'near');
  assert.equal(placeOf({ y: 1700, h: 500 }, 0, 800), 'far');
  assert.equal(placeOf({ y: 0, h: 500 }, 1000, 800), 'near');
  assert.equal(placeOf({ y: 0, h: 500 }, 1400, 800), 'far');
});
test('a feed follows scrolling, and pauses behind another screen', () => {
  const n = nearScreen(800); let told = 0; const off = n.sub(() => told++);
  n.box('a', { y: 0, h: 500 }); assert.equal(n.of('a'), 'here');
  n.look(false); assert.equal(n.of('a'), 'near'); n.look(true);
  n.scroll(3000, 800); assert.equal(n.of('a'), 'far'); assert.equal(told, 4);
  off(); n.scroll(0, 800); assert.equal(told, 4);
});
test('many asks become two', async () => {
  let n = 0; const f = atMost(() => n++, 20); for (let i = 0; i < 50; i++) f(); assert.equal(n, 1);
  await new Promise(r => setTimeout(r, 200)); assert.equal(n, 2); f(); assert.equal(n, 3);      // 200 ms, not 70: on a busy machine the trailing call can fire late and start a new 20 ms window
});
test('a message is drawn until it is measured and well off the screen', () => {
  assert.equal(close(undefined, 0, 800), true); assert.equal(close({ y: 3000, h: 60 }, 0, 800), true);
  assert.equal(close({ y: 3300, h: 60 }, 0, 800), false); assert.equal(close({ y: 0, h: 60 }, 2000, 800), true); assert.equal(close({ y: 0, h: 60 }, 2600, 800), false);
});
test('the end of the last call is told once', () => {
  const c = callCounter(); let n = 0; c.over(() => n++); const a = c.hold(), b = c.hold(); a(); a(); assert.equal(n, 0); b(); b(); assert.equal(n, 1);
});
test('a chat row is measured in the list itself, outside swipe-to-reply (inside it y is 0 and a long chat went blank)', () => {
  const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8'); const row = read('../src/chat/FarRow.tsx'), page = read('../src/chat/screens/Chats.tsx');
  assert.equal(row.split('near.boxes[id] =').length, 2); assert.ok(row.indexOf('near.boxes[id] =') > row.indexOf('function RowPlace'));
  assert.match(page, /<RowPlace near=\{near\} id=\{m\.id\}><SwipeToReply/); assert.match(page, /<\/SwipeToReply><\/RowPlace>/);
});
