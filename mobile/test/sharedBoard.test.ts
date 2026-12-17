import { test } from 'node:test';
import assert from 'node:assert/strict';
import { addMark, boardSize, keyNote, lastOf, makeMark, MAX_PTS, newBoard, openMark, readKeyNote, sealMark } from '../src/chat/boardCore';

test('a mark opens only with this board’s key, and only as the mark it is', () => {
  const a = newBoard(), b = newBoard(), m = makeMark('u1', '#E4572E', 0.006, [[0.1, 0.1], [0.5, 0.5], [2, -1]])!, box = sealMark(a.id, a.key, m), x = { ref: m.ref, by: 'u1', box };
  assert.deepEqual(openMark(a.id, a.key, x), m); assert.deepEqual(m.p.at(-1), [1, 0]);
  assert.ok(!Buffer.from(box, 'base64').toString('latin1').includes('E4572E') && /^[A-Za-z0-9+/]+=*$/.test(box));
  assert.equal(openMark(a.id, b.key, x), null); assert.equal(openMark(b.id, a.key, x), null);
  assert.equal(openMark(a.id, a.key, { ...x, by: 'u2' }), null); assert.equal(openMark(a.id, a.key, { ...x, ref: 'ffffffffffffffff' }), null); assert.equal(openMark(a.id, a.key, { ...x, box: box.slice(4) }), null);
});
test('the key note belongs to one board', () => { const a = newBoard(); assert.equal(readKeyNote(a.id, keyNote(a.id, a.key)), a.key); assert.equal(readKeyNote('0000000000000000', keyNote(a.id, a.key)), null); assert.equal(readKeyNote(a.id, null), null); });
test('dots, words and long lines', () => {
  assert.equal(makeMark('u', '#000000', 0.01, [[0.2, 0.2]])!.p.length, 2); assert.equal(makeMark('u', '#000000', 0.01, [[0.2, 0.2]], '  '), null); assert.equal(makeMark('u', '#000000', 0.01, [[0.2, 0.2]], ' வணக்கம் ')!.s, 'வணக்கம்');
  const long = makeMark('u', '#000000', 0.01, Array.from({ length: 5000 }, (_, i) => [i % 2, i / 5000] as [number, number]))!; assert.ok(long.p.length <= MAX_PTS); assert.ok(sealMark('a'.repeat(16), newBoard().key, long).length < 24_000);
  assert.deepEqual(openMark('a'.repeat(16), newBoard().key, { ref: long.ref, by: 'u', box: '' }), null);
});
test('twice is once, and undo takes my own last one', () => { const m = makeMark('u1', '#000000', 0.01, [[0, 0]])!, n = makeMark('u2', '#000000', 0.01, [[0, 0]])!; const l = addMark(addMark(addMark([], m), n), m); assert.equal(l.length, 2); assert.equal(lastOf(l, 'u1')!.ref, m.ref); assert.equal(lastOf(l, 'u3'), null); });
test('the board fits the page', () => { const s = boardSize(360, 800, 380); assert.ok(s.w <= 328 && s.h <= 421); });
