import { test } from 'node:test';
import assert from 'node:assert/strict';
import { keepSame } from '../src/lib/keepSame.ts';
import { mergePage, putMsg } from '../src/lib/msgPages.ts';
import { chatSync } from '../src/lib/chatSync.ts';

const copy = <T>(x: T): T => JSON.parse(JSON.stringify(x));
const msg = (n: number, x: any = {}) => ({ id: `m${n}`, at: n, text: `t${n}`, reactions: [] as any[], poll: null, ...x });

test('the same answer again gives the very same objects', () => {
  const was = { items: [{ id: 'a', n: 1, tags: ['x'] }, { id: 'b', n: 2, tags: [] }], next: null };
  assert.equal(keepSame(was, copy(was)), was);
});
test('one changed row: only that row is new, whatever its place', () => {
  const was = [{ id: 'a', n: 1 }, { id: 'b', n: 2 }, { id: 'c', n: 3 }];
  const now = keepSame(was, [{ id: 'new', n: 0 }, { id: 'a', n: 1 }, { id: 'b', n: 9 }, { id: 'c', n: 3 }]);
  assert.notEqual(now, was); assert.equal(now[1], was[0]); assert.equal(now[3], was[2]); assert.deepEqual(now[2], { id: 'b', n: 9 });
  assert.deepEqual(now.map(x => x.id), ['new', 'a', 'b', 'c']);
});
test('the new answer always wins: fields gone, fields added, other kinds, another order', () => {
  assert.deepEqual(keepSame({ a: 1, b: 2 }, { a: 1 }), { a: 1 });
  assert.deepEqual(keepSame({ a: 1 }, { a: 1, b: undefined }), { a: 1, b: undefined });
  assert.deepEqual(keepSame([1, 2], { 0: 1 }), { 0: 1 }); assert.deepEqual(keepSame({ a: 1 }, null), null); assert.equal(keepSame(null, 'x'), 'x');
  const l = [{ id: 'a' }, { id: 'b' }]; const turned = keepSame(l, [{ id: 'b' }, { id: 'a' }]); assert.notEqual(turned, l); assert.deepEqual(turned.map(x => x.id), ['b', 'a']); assert.equal(turned[0], l[1]);
  const d = new Date(5); assert.equal(keepSame({ at: new Date(5) }, { at: d }).at, d);      // not a plain value: as given
  assert.deepEqual(keepSame([{ id: 'a', n: 1 }, { id: 'a', n: 2 }], [{ id: 'a', n: 1 }, { id: 'a', n: 2 }]), [{ id: 'a', n: 1 }, { id: 'a', n: 2 }]);      // the same id twice
});
test('a chat that is loaded again with nothing new keeps its list; one new message keeps the others', () => {
  const was = [1, 2, 3].map(n => msg(n)); assert.equal(mergePage(was, copy(was), null, true), was);
  const now = mergePage(was, [...copy(was), msg(4)], null, true); assert.equal(now.length, 4); was.forEach((m, i) => assert.equal(now[i], m));
  const liked = mergePage(was, [msg(1), msg(2, { reactions: [{ moji: 3, by: 'x' }] }), msg(3)], null, true); assert.equal(liked[0], was[0]); assert.equal(liked[1].reactions.length, 1); assert.equal(liked[2], was[2]);
  assert.equal(putMsg(was, copy(was[1])), was);
});
test('what this phone opened in a sealed message stays after the chat is loaded again: words, photos and the key note', () => {
  const enc = { n: 1 }, mine = { plain: 'look', media: [{ url: '/media/x' }], keyState: 'changed', unverified: true };
  const was: any[] = [msg(1, { enc, ...mine })];
  const again: any = mergePage(was, [msg(1, { enc })] as any[], null, true)[0]; assert.deepEqual(again.media, mine.media); assert.equal(again.keyState, 'changed'); assert.equal(again.unverified, true); assert.equal(again, was[0]);
  const liked: any = mergePage(was, [msg(1, { enc, starred: true })] as any[], null, true)[0]; assert.equal(liked.starred, true); assert.deepEqual(liked.media, mine.media);
  const put: any = putMsg(was, msg(1, { enc, pinned: true }) as any)[0]; assert.equal(put.pinned, true); assert.deepEqual(put.media, mine.media);
});
test('other words under the same id, or an unsent message, take nothing from the old one', () => {
  const was: any[] = [msg(1, { enc: { n: 1 }, plain: 'secret', media: [1], keyState: 'first' })];
  for (const m of [msg(1, { enc: { n: 2 } }), msg(1, { enc: null, deleted: true })]) { const x: any = mergePage(was, [m] as any[], null, true)[0]; assert.equal(x.plain, undefined); assert.equal(x.media, undefined); assert.equal(x.keyState, undefined); }
});
test('polling a chat where nothing happens hands over the same list each time', async () => {
  const srv = [1, 2, 3].map(n => msg(n)); const seen: any[] = []; let list: any[] = [], older: any;
  const s = chatSync<any>({ page: async () => copy(srv), get: () => list, set: (_, l, o) => { list = l; older = o; seen.push(l); }, older: () => older, account: () => 'a' });
  await s.open('c'); await s.open('c'); await s.open('c'); assert.equal(seen[1], seen[0]); assert.equal(seen[2], seen[0]);
});
