import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mergePage, putMsg } from '../src/lib/msgPages.ts';

const row = (n: number, x: any = {}) => ({ id: `m${n}`, at: n, ...x });
const range = (a: number, b: number) => Array.from({ length: b - a + 1 }, (_, i) => row(a + i));
const ids = (xs: any[]) => xs.map(m => m.at);

test('an older page goes in front, no duplicates, no gap, even if new messages arrived meanwhile', () => {
  let l = mergePage([], range(201, 300), null, false);
  const cursor = l[0];
  l = mergePage(l, range(203, 302), null, false);            // two new messages land while the older page loads
  l = mergePage(l, range(101, 200), cursor, false);
  assert.deepEqual(ids(l), ids(range(101, 302)));
  l = mergePage(l, range(1, 100), l[0], true);
  assert.deepEqual(ids(l), ids(range(1, 302)));
});
test('a newest page that does not touch the list drops it instead of hiding a gap', () => {
  assert.deepEqual(ids(mergePage(range(1, 100), range(301, 400), null, false)), ids(range(301, 400)));
});
test('an older page that arrives after the list was reset is ignored', () => {
  assert.deepEqual(ids(mergePage(range(301, 400), range(1, 100), row(201), false)), ids(range(301, 400)));
});
test('rows missing from a page (deleted, expired) leave the list; expired ones go everywhere', () => {
  const l = mergePage(range(1, 300), range(201, 300).filter(m => m.at !== 250), null, false);
  assert.equal(l.some(m => m.at === 250), false); assert.equal(l.length, 299);
  const e = mergePage([row(1, { expiresAt: 5 }), ...range(2, 10)], range(6, 10), null, false, 50);
  assert.deepEqual(ids(e), [2, 3, 4, 5, 6, 7, 8, 9, 10]);
});
test('a short page is the start of the chat; an empty chat empties the list', () => {
  assert.deepEqual(ids(mergePage(range(1, 50), range(20, 50), null, true)), ids(range(20, 50)));
  assert.deepEqual(mergePage(range(1, 3), [], null, true), []);
});
test('messages in the same millisecond are all kept once', () => {
  const l = [{ id: 'b', at: 5 }, { id: 'c', at: 5 }];
  assert.deepEqual(mergePage(l, [{ id: 'a', at: 5 }], l[0], true).map(m => m.id), ['a', 'b', 'c']);
});
test('decrypted text survives a refetch only for the same ciphertext; view-once state comes from the server', () => {
  const l: any[] = [row(1, { enc: { n: 1 }, plain: 'hi' }), row(2, { enc: { n: 2 }, plain: 'old' }), row(3, { opened: false })];
  const m: any[] = mergePage(l, [row(1, { enc: { n: 1 } }), row(2, { enc: { n: 9 } }), row(3, { opened: true })] as any[], null, true);
  assert.equal(m[0].plain, 'hi'); assert.equal(m[1].plain, undefined); assert.equal(m[2].opened, true);
  assert.equal((putMsg(l, row(1, { enc: null, deleted: true }))[0] as any).plain, undefined);
});
