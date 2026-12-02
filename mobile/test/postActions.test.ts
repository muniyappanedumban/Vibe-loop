// vlq #377: delete / archive / Undo must touch only that Drop. Same zustand + immer store type as the app.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { create } from 'zustand';
import { immer } from 'zustand/middleware/immer';
import { feedList, makePostActions } from '../src/lib/postActions.ts';

type P = { id: string; by: string; likes: number };
const P = (id: string): P => ({ id, by: 'me', likes: 0 });
function setup() {
  const st = create<{ posts: P[] }>()(immer(() => ({ posts: [P('a'), P('b'), P('c')] })));
  let removed: any = {}; const toasts: any[] = []; const calls: string[] = []; let restored = 0; let open: any;
  const acts = makePostActions<P>({ posts: () => st.getState().posts, setPosts: f => st.setState({ posts: f(st.getState().posts) }), removed: () => removed,
    setRemoved: f => { removed = f(removed); }, flash: (text, kind = 'ok', undo) => { toasts.push({ text, kind, undo }); }, restored: () => { restored++; },
    api: (m, path) => { calls.push(m + ' ' + path); return new Promise((ok, no) => { open = { ok, no }; }); } });
  return { st, acts, toasts, calls, removed: () => removed, restored: () => restored, ids: () => st.getState().posts.map(p => p.id).join(''),
    ok: async (run: Promise<any>) => { open.ok({}); await run; }, refuse: async (run: Promise<any>, e: any = { status: 500, message: 'Server said no' }) => { open.no(e); await run; },
    feed: (server: P[]) => feedList(server, st.getState().posts, removed, []).map(p => p.id).join('') };
}
const meanwhile = (x: any) => x.st.setState((s: any) => { s.posts.find((p: any) => p.id === 'a').likes = 5; s.posts.unshift(P('new')); s.posts = s.posts.filter((p: any) => p.id !== 'c'); });

test('delete: gone at once, stays gone, one request', async () => {
  const x = setup(); const r = x.acts.remove(x.st.getState().posts[1]); assert.equal(x.ids(), 'ac'); assert.equal(x.feed([P('a'), P('b'), P('c')]), 'ac');
  x.acts.remove(P('b')); await x.ok(r); assert.deepEqual(x.calls, ['DELETE /posts/b']); assert.equal(x.ids(), 'ac'); assert.equal(x.toasts.at(-1).text, 'Drop deleted');
});
test('delete refused: only that Drop returns; a like, a new post and another removal made meanwhile survive', async () => {
  const x = setup(); const r = x.acts.remove(x.st.getState().posts[1]); meanwhile(x); await x.refuse(r);
  assert.equal(x.ids().replace('new', 'N').split('').sort().join(''), 'Nab'); assert.equal(x.st.getState().posts.find(p => p.id === 'a')!.likes, 5);
  assert.equal(x.toasts.at(-1).text, 'Server said no'); assert.equal(x.toasts.at(-1).kind, 'err'); assert.deepEqual(x.removed(), {}); assert.equal(x.feed([P('a'), P('b')]), 'ab');
});
test('delete refused: the Drop comes back with its latest likes, not the copy the card was drawn with', async () => {
  const x = setup(); const drawn = x.st.getState().posts[1]; x.st.setState(s => { s.posts[1].likes = 9; }); const r = x.acts.remove(drawn); await x.refuse(r);
  assert.equal(x.st.getState().posts.find(p => p.id === 'b')!.likes, 9);
});
test('delete: a refresh during the request does not bring it back', async () => {
  const x = setup(); const r = x.acts.remove(x.st.getState().posts[1]); x.st.setState({ posts: [P('a'), P('b'), P('c')] }); await x.ok(r); assert.equal(x.ids(), 'ac');
});
test('delete refused after a refresh: no duplicate', async () => {
  const x = setup(); const r = x.acts.remove(x.st.getState().posts[1]); x.st.setState({ posts: [P('a'), P('b'), P('c')] }); await x.refuse(r); assert.equal(x.ids(), 'abc');
});
test('delete: already gone on the server counts as deleted', async () => {
  const x = setup(); const r = x.acts.remove(x.st.getState().posts[1]); await x.refuse(r, { status: 404, message: 'Not found' }); assert.equal(x.ids(), 'ac'); assert.equal(x.toasts.at(-1).kind, 'ok');
});
test('archive refused: nothing moves and the server message shows', async () => {
  const x = setup(); const r = x.acts.archive(x.st.getState().posts[1]); assert.equal(x.ids(), 'abc'); await x.refuse(r); assert.equal(x.ids(), 'abc'); assert.equal(x.toasts.at(-1).text, 'Server said no');
});
test('archive + Undo: back in its place, changes made meanwhile survive, feed asked to reload', async () => {
  const x = setup(); await x.ok(x.acts.archive(x.st.getState().posts[1])); assert.equal(x.ids(), 'ac'); meanwhile(x);
  x.toasts.at(-1).undo(); await x.ok(Promise.resolve()); await new Promise(r => setTimeout(r));
  assert.equal(x.st.getState().posts.filter(p => p.id === 'b').length, 1); assert.equal(x.st.getState().posts.find(p => p.id === 'a')!.likes, 5); assert.ok(x.ids().includes('new')); assert.equal(x.restored(), 1);
});
test('archive, feed refresh without it, then Undo: back once, feed asked to reload', async () => {
  const x = setup(); await x.ok(x.acts.archive(x.st.getState().posts[1])); x.st.setState({ posts: [P('a'), P('c')] }); assert.equal(x.feed([P('a'), P('c')]), 'ac');
  await (async () => { const r = x.acts.undoArchive('b'); await x.ok(r); })(); assert.equal(x.ids(), 'abc'); assert.equal(x.restored(), 1); assert.equal(x.feed([P('a'), P('b'), P('c')]), 'abc');
});
test('Undo refused: still archived, error shown', async () => {
  const x = setup(); await x.ok(x.acts.archive(x.st.getState().posts[1])); const r = x.acts.undoArchive('b'); await x.refuse(r);
  assert.equal(x.ids(), 'ac'); assert.equal(x.removed().b, 'archived'); assert.equal(x.toasts.at(-1).kind, 'err'); assert.equal(x.restored(), 0);
});
