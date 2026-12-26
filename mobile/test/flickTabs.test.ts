import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { asked, broke, came, cleared, endOf, KEEP_MS, left, pageOf, pagesOf, stillGood, tabOf, videoAt, without, type Tabs } from '../src/lib/flickTabs';
type V = { id: string }; const v = (...x: string[]): V[] => x.map(id => ({ id })); const ids = (t: Tabs<V>, k: string) => tabOf(t, k).items.map(p => p.id).join('');
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
test('an answer that comes late goes into its own tab', () => {
  let t: Tabs<V> = asked(asked({}, 'foryou'), 'fresh'); t = came(t, 'fresh', v('x', 'y'), null, null, 1000); t = came(t, 'foryou', v('a', 'b'), 'p2', null, 2000);
  assert.equal(ids(t, 'fresh') + '|' + ids(t, 'foryou'), 'xy|ab'); assert.equal(tabOf(t, 'fresh').loading, false);
});
test('the next page is added once, and one that belongs to an older list is dropped', () => {
  let t: Tabs<V> = came({}, 'a', v('1', '2'), 'p2', null, 0); t = came(asked(t, 'a'), 'a', v('2', '3', '3'), 'p3', 'p2', 5); assert.equal(ids(t, 'a'), '123'); assert.equal(tabOf(t, 'a').at, 0);
  t = came(t, 'a', v('9'), 'n2', null, 10);      // pulled to refresh
  assert.equal(came(t, 'a', v('4'), 'p4', 'p3', 11), t); assert.equal(ids(t, 'a'), '9');
});
test('what the person is watching stays when the server answers', () => {
  const t = came({}, 'a', v('n1', 'own', 'n2'), null, null, 1, v('own')); assert.deepEqual(tabOf(t, 'a').items.map(p => p.id), ['own', 'n1', 'n2']);
});
test('a page that fails keeps the list, and the last page says so', () => {
  let t: Tabs<V> = came({}, 'a', v('1'), 'p2', null, 1); assert.equal(endOf(tabOf(t, 'a'), true), 'more'); t = asked(t, 'a'); assert.equal(endOf(tabOf(t, 'a'), true), 'more');
  t = broke(t, 'a'); assert.equal(ids(t, 'a'), '1'); assert.equal(endOf(tabOf(t, 'a'), true), 'failed'); t = came(t, 'a', v('2'), null, 'p2', 2); assert.equal(endOf(tabOf(t, 'a'), true), 'end'); assert.equal(endOf(tabOf(t, 'a'), false), 'failed');
});
test('a tab is kept for ten minutes with its place; an empty one is asked again', () => {
  const t = left(came({}, 'a', v('1', '2', '3'), null, null, 1000), 'a', 2); assert.ok(stillGood(tabOf(t, 'a'), 1000 + KEEP_MS - 1)); assert.ok(!stillGood(tabOf(t, 'a'), 1000 + KEEP_MS)); assert.equal(tabOf(t, 'a').page, 2);
  assert.ok(!stillGood(tabOf(came({}, 'a', [], null, null, 1000), 'a'), 1000)); assert.equal(ids(cleared(t, 'a'), 'a'), '');
});
test('a video the person hid goes from every tab', () => { const t = without(came(came({}, 'a', v('1', '2'), null, null, 1), 'b', v('2', '3'), null, null, 1), '2'); assert.equal(ids(t, 'a') + '|' + ids(t, 'b'), '1|3'); });
test('the pages: videos, one sponsored after the third, and a last one; none without a video', () => {
  const ad = { id: 'ad' }; const say = (x: any[]) => x.map(p => p.id).join(' ');
  assert.deepEqual([say(pagesOf(v('1', '2', '3', '4'), ad)), say(pagesOf(v('1', '2'), ad)), say(pagesOf(v('1'), null)), say(pagesOf([], ad))], ['1 2 3 ad 4 end', '1 2 end', '1 end', '']);
  for (const on of [true, false]) { const p = pagesOf(v('1', '2', '3', '4', '5'), on ? ad : null); for (let i = 0; i < 5; i++) assert.equal((p[pageOf(i, on)] as V).id, String(i + 1)); for (const i of [0, 1, 2, 4]) assert.equal(videoAt(pageOf(i, on), on), i); }
});
test('wired: the tabs stand on every page, the player gets the cover, and nobody is moved by an ad that comes late', () => {
  const t = src('screens/Social.tsx'); assert.equal((t.match(/\{head\}|head=\{head\}/g) ?? []).length, 3);      // on a video, in an empty tab, after the last video
  assert.match(t, /poster=\{posterOf\(p\)\} keepPlace edit=/); assert.match(t, /at\.current < AD_AFTER\) at0\.current = true/); assert.match(t, /if \(!viewableItems\?\.length && listNow\.current\.list\.length\) return;/);
  assert.match(t, /onPress=\{\(\) => openTab\(k\)\} accessibilityRole="tab"/); assert.doesNotMatch(t, /onPress=\{\(\) => setFmode\(k\)\}/);
  assert.match(t, /const speaker = !sideOn && isVid \? <RailSpeaker /); assert.match(t, /\{isVid && !sideOn \? <RailSpeaker /); assert.match(t, /\{clean && speaker \? /);      // one speaker on every look, also with the buttons as words
});
