import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as W from '../src/lib/watchFeed.ts';
import { feedList } from '../src/lib/postActions.ts';
import { shown } from '../src/lib/viewerSet.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const abs = (u: string) => u, read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
const v = (id: string, by = 'u', o: any = {}): any => ({ id, by, kind: 'motion', mediaKind: 'video', mediaUrl: `/${id}.mp4`, text: id, ...o });
const none: W.Hidden = { posts: [], authors: [] }; const ids = (l: any[]) => l.map(p => p.id);

test('the stream: only Drops with a video, in feed order, each once', () => {
  const f = [v('a'), { id: 'ph', by: 'u', mediaUrl: '/p.jpg' }, { id: 't', by: 'u', kind: 'thought', text: 'x' }, v('c', 'u', { mediaUrl: null, media: [{ url: '/1.jpg', kind: 'image' }, { url: '/2.mp4', kind: 'video' }] }), v('a'), v('d', 'u', { edit: { duetOf: 'x' } }), v('au', 'u', { kind: 'audio' }), v('e')];
  assert.deepEqual(ids(W.watchList(f, none, abs)), ['a', 'c', 'e']);
});
test("the feed's own rules come first: deleted Drops and blocked people never enter", () => {
  const f = feedList([v('a'), v('b', 'bad'), v('c'), v('d')], [], { c: 'deleted' }, ['bad']); assert.deepEqual(ids(W.watchList(f, none, abs)), ['a', 'd']);
});
test('what the person hid on a card: that Drop, or the author; Undo brings it back', () => {
  const f = [v('a', 'x'), v('b', 'y'), v('c', 'x')]; const see = (h: W.Hidden) => ids(W.watchList(f, h, abs));
  let h = W.hide(none, f[1], 'post'); assert.deepEqual(see(h), ['a', 'c']); assert.deepEqual(W.hide(h, f[1], 'post').posts, ['b']); h = W.hide(h, f[1], null); assert.deepEqual(see(h), ['a', 'b', 'c']);
  for (const r of ['author', 'muted']) { h = W.hide(none, f[0], r); assert.deepEqual(see(h), ['b']); assert.deepEqual(see(W.hide(h, f[0], null)), ['a', 'b', 'c']); }
  assert.deepEqual(none, { posts: [], authors: [] });
});
test('up and down, and the ends', () => { const l = [v('a'), v('b')]; assert.equal(W.neighbour(l, l, 'a', 1), 'b'); assert.equal(W.neighbour(l, l, 'b', -1), 'a'); assert.equal(W.neighbour(l, l, 'a', -1), null); assert.equal(W.neighbour(l, l, 'b', 1), null); });
test('the current Drop disappears: a sentence stays, and a swipe goes to the nearest one left in that direction', () => {
  const was = ['a', 'b', 'c', 'd', 'e'].map(i => v(i)); const now = [was[0], was[4]];
  assert.equal(W.neighbour(was, now, 'c', 1), 'e'); assert.equal(W.neighbour(was, now, 'c', -1), 'a'); assert.equal(W.neighbour(was, [was[0]], 'c', 1), null); assert.equal(W.neighbour([], now, 'c', 1), null);
  const it = W.watchItems(undefined, 'c', abs); assert.equal(it.length, 1); assert.equal(it[0].uri, ''); assert.equal(shown(it[0], 0), 'missing');
});
test('pages: near the end only, one at a time, not after a failure, and not for ever when they bring no video', () => {
  const l = ['a', 'b', 'c', 'd'].map(i => v(i)); const o = { more: true, loading: false, failed: false, empty: 0 };
  assert.equal(W.wantsPage(l, 'a', o), false); assert.equal(W.wantsPage(l, 'b', o), false); assert.equal(W.wantsPage(l, 'c', o), true); assert.equal(W.wantsPage(l, 'd', o), true);
  for (const x of [{ more: false }, { loading: true }, { failed: true }, { empty: W.MAX_EMPTY }]) assert.equal(W.wantsPage(l, 'd', { ...o, ...x }), false);
  assert.equal(W.wantsPage(l, 'd', { ...o, empty: W.MAX_EMPTY - 1 }), true); assert.equal(W.wantsPage(l, 'gone', o), false); assert.equal(W.wantsPage([v('a')], 'gone', o), false);
});
test("a video is drawn with the Drop's lens and place, like its card", () => { const [i] = W.watchItems(v('a', 'u', { lens: 'warm', place: 'Salem' }), 'a', abs); assert.equal(i.lens, 'warm'); assert.equal(i.city, 'Salem'); });
// Read from the source (these screens can't be rendered in node).
const home = read('../src/screens/Social.tsx'), feed = read('../src/components/WatchFeed.tsx'), view = read('../src/components/MediaViewer.tsx');
test('OFF is today: a tap on a card opens the Drop, and nothing is drawn', () => {
  assert.match(home, /if \(onWatch && [^;]*return onWatch\([^;]*\); if \(!inDetail\) return navigation\.navigate\('PostDetail', \{ id: p\.id \}\);/);      // owner 29 Dec: a video opens the player at once, whatever the viewer switch says
  assert.match(home, /\{watch && \(nvOn \|\| watch\.video\) \? <WatchFeed /); assert.match(home, /const stream = watch \? /);
});
test('one clip at a time: cards behind stop, the open Drop is the only one drawn, another Drop starts afresh', () => {
  assert.match(home, /active=\{!watch\}/); assert.equal((feed.match(/<MediaViewer /g) ?? []).length, 1); assert.doesNotMatch(feed, /VideoClip|FlatList|\.map\(/); assert.match(view, /<Shell key=\{source\.set \?\? ''\}/); assert.match(feed, /set: id,/);
});
test('it fetches nothing itself; pages come from the feed, and only from its own list', () => {
  for (const bad of [/\bcall\(/, /fetch\(/, /apiCall/, /lib\/api/]) { assert.doesNotMatch(feed, bad); assert.doesNotMatch(read('../src/lib/watchFeed.ts'), bad); }
  assert.match(home, /loadMore=\{\(\) => fetchTab\(srv\.next\)\}/); assert.match(home, /watchList\(online\(\) && srv\.key === key && srv\.items\.length \? feedList\(srv\.items, st\.posts, removedMap, st\.blocked\) : list, hidden,/);
});
test('a paid placement keeps its label, and views are counted for what is on screen only', () => {
  assert.match(home, /\(p as any\)\.boosted \? \(p as any\)\.boostLabel \?\? '/); assert.match(view, /s\.who\.tag \? <Text style=\{x\.tag\}>\{s\.who\.tag\}/);
  assert.match(feed, /viewStart\(id, 'feed', list\); return \(\) => viewEnd\(id\)/); assert.match(home, /const openWatch = [^\n]*for \(const id of seen\.current\) viewEnd\(id\)/); assert.match(home, /const closeWatch = [^\n]*viewStart\(id, 'feed'\)/);
});
test('it never stays above another screen', () => assert.match(home, /addListener\?\.\('blur', \(\) => setWatch\(null\)\)/));
test('pulling down on the first one closes; its buttons say where the ends are', () => {
  assert.match(view, /if \(l\.s\.vertical\.hasDown === false\) l\.close\(\); else l\.s\.vertical\.down\(\);/);
  assert.match(view, /label="Previous post" t="up" off=\{s\.vertical\.hasDown === false\}/); assert.match(view, /label="Next post" t="down" off=\{s\.vertical\.hasUp === false\}/);
});
test('hiding a card tells the stream, Undo too', () => assert.match(home, /if \(gone\) \{ goneOnce\.current = true; onHide\?\.\(p, String\(gone\.reason\)\); \} else if \(goneOnce\.current\) \{ goneOnce\.current = false; onHide\?\.\(p, null\); \}/));

const hook = read('../src/screens/useWatch.tsx');
test('Nearby and the Drop page: off gives the card nothing, and nothing is drawn', () => {
  assert.match(hook, /onWatch: \(p: Post, index: number\) => \{ if \(on \|\| videoPost\(p\)\) setAt\(/); assert.match(hook, /view: at && \(on \|\| at\.video\) \? <WatchFeed /); assert.match(hook, /const stream = at \? /);
  for (const f of ['Nearby', 'PostMedia']) { const s = read(`../src/screens/${f}.tsx`); assert.match(s, /\{w\.view\}/); assert.match(s, /!w\.open\} onWatch=\{w\.onWatch\} onHide=\{w\.onHide\}/); }
});
test('both use the same list rules as Home: deletes, blocks, hidden cards, label, blur', () => {
  assert.match(hook, /watchList\(feedList\(o\.list, posts, removed, blocked\), hidden,/); assert.match(hook, /\(p as any\)\.boosted \? \(p as any\)\.boostLabel \?\? 'Boosted'/); assert.match(hook, /addListener\?\.\('blur', \(\) => setAt\(null\)\)/);
});
test('the Drop page: this Drop, then the existing Flicks feed; asked for only once opened; a Drop that is not public opens alone', () => {
  assert.equal((hook.match(/call<any>\(/g) ?? []).length, 1); assert.match(hook, /\/feed\/v2\?mode=foryou&kind=video/); assert.match(read('../src/screens/Social.tsx'), /const k = fmodeRef\.current,[\s\S]{0,300}flicksPath\(k, cursor\)/); assert.match(read('../src/lib/chatExtras.ts'), /\/feed\/v2\?mode=\$\{mode\}&kind=video/);
  assert.match(hook, /const alone = !p \|\| p\.scheduled \|\| p\.audience !== 'public'/); assert.match(hook, /more: !alone && /); assert.match(hook, /alone \? \[p\] : \[p, \.\.\.f\.items\.filter\(q => q\.id !== p\.id\)\]/);
  assert.equal((hook.match(/g === gen\.current/g) ?? []).length, 2); assert.doesNotMatch(hook, /useEffect\([^\n]*load\(/);   // a late page belongs to the Drop it was asked for
});
test('Nearby pages through its own list only', () => { const s = read('../src/screens/Nearby.tsx'); assert.match(s, /list: items \?\? \[\], more: next != null && !!pos, loading: busy, failed: !!err, loadMore: \(\) => \{ if \(pos && next != null\) load\(pos, radius, next\); \}/); });
