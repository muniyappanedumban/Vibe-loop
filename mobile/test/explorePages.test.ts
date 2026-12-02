// Explore paging: page 2 loads with the cursor, duplicates are dropped, and it stops at next = null.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { loadExplorePage, exploreEmpty, explorePath } from '../src/lib/explorePages.ts';
const pages: Record<string, { items: any[]; next: string | null }> = {
  '/feed/v2?mode=trending': { items: [{ id: 'a' }, { id: 'b' }], next: 'c2' },
  '/feed/v2?mode=trending&cursor=c2': { items: [{ id: 'b' }, { id: 'c' }], next: null },
};
test('page 2 loads with the cursor, drops duplicates, then stops at next = null', async () => {
  const calls: string[] = []; const get = async (p: string) => { calls.push(p); return pages[p]; };
  let st = await loadExplorePage(get, exploreEmpty('k'), null);
  assert.deepEqual(st.items.map(p => p.id), ['a', 'b']); assert.equal(st.next, 'c2'); assert.equal(st.done, false);
  st = await loadExplorePage(get, st, null);
  assert.deepEqual(st.items.map(p => p.id), ['a', 'b', 'c']); assert.equal(st.done, true);
  st = await loadExplorePage(get, st, null);
  assert.deepEqual(calls, ['/feed/v2?mode=trending', '/feed/v2?mode=trending&cursor=c2']);   // no third call after the last page
});
test('tag goes to the server without the #', () => assert.equal(explorePath('#chai', null), '/feed/v2?mode=trending&tag=chai'));
