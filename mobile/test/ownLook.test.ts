// LoopVib names and places (features.ownNames, OFF): who sees them, the words, and the new layouts' rules.
import test from 'node:test';
import assert from 'node:assert/strict';
import { facesOf, freshBy, mosaicOf, newFromPicks, OWN_GLOW, OWN_HUSH, ownLabel, ownOffered, ownOn, ownOrTranslated, ownWordOf, placeFor, sharedOf } from '../src/lib/ownLook.ts';
import { SIMPLE_GLOW, SIMPLE_HUSH } from '../src/lib/simpleMode.ts';

const F = { ownNames: true, skyline: true }, C = { words: { watch: 'Look on' }, mayGoBack: true };
test('off by default; the person can go back, unless the admin says no', () => {
  assert.equal(ownOn({}, C, {}), false); assert.equal(ownOn({ ownNames: true }, C, {}), false); assert.equal(ownOn(F, null, {}), false); assert.equal(ownOn(F, C, undefined), true);
  assert.equal(ownOn(F, C, { plain: true }), false); assert.equal(ownOffered(F, C), true); assert.equal(ownOn(F, { ...C, mayGoBack: false }, { plain: true }), true);
});
test('words: the admin’s first, then ours; only labels that stand alone', () => {
  assert.equal(ownWordOf('watch', C), 'Look on'); assert.equal(ownWordOf('talks', C), 'Talks'); assert.equal(ownWordOf('calls', C, 'Calls'), 'Calls'); assert.equal(ownLabel('Flicks', C), 'Look on'); assert.equal(ownLabel('Fans', null), 'Supporters');
  assert.equal(ownLabel('Pinned', C), null); assert.equal(ownLabel('Your Flicks', C), null);      // pinned chats keep their word
});
test('a translated plain word wins over an English word of ours', () => {
  const hi: Record<string, string> = { 'name.Videos': 'वीडियो' }; const say = (k: string, d: string) => hi[k] ?? d;
  assert.equal(ownOrTranslated('Watch', 'Videos', say), 'वीडियो'); assert.equal(ownOrTranslated('Talks', 'Chats', say), 'Talks'); hi['name.Watch'] = 'देखो'; assert.equal(ownOrTranslated('Watch', 'Videos', say), 'देखो');
});
test('every place in the bar is a page the simple app already has', () => {
  const has = new Set([...SIMPLE_GLOW, ...SIMPLE_HUSH].map(t => t.route)); for (const p of [...OWN_GLOW, ...OWN_HUSH]) assert.ok(has.has(p.route), p.route);
  assert.equal(placeFor(OWN_GLOW, 'Explore'), null); assert.equal(placeFor(OWN_HUSH, 'Inbox', r => (r === 'Chats' ? 'Inbox' : r))?.id, 'talks');
});
test('faces: pinned first, nobody twice', () => {
  const r = facesOf([{ id: 'a' }, { id: 'b' }, { id: 'c', pinned: true }, { id: 'd' }], 2); assert.deepEqual(r.faces.map(x => x.id), ['c', 'a']); assert.deepEqual(r.rest.map(x => x.id), ['b', 'd']);
});
test('home: three pictures or none; new posts from the people I picked', () => {
  const L = [{ id: '1', u: 'x' }, { id: '2', u: '' }, { id: '3', u: 'x' }, { id: '4', u: 'x' }]; const m = mosaicOf(L, p => p.u); assert.deepEqual([m.big.length, m.rest.map(p => p.id)], [3, ['2']]); assert.equal(mosaicOf(L.slice(0, 3), p => p.u).rest.length, 3);
  assert.equal(newFromPicks([{ by: 'a', at: 50 }, { by: 'b', at: 90 }, { by: 'a', at: 95 }], ['a'], 60, 100), 1); assert.equal(freshBy([{ id: '1', by: 'a' }, { id: '2', by: 'a' }], ['1'], 'a'), 1);
});
test('one talk: counts pictures, plans and links, and only those', () => { assert.deepEqual(sharedOf([{ kind: 'image' }, { kind: null, plan: true }, { link: true }, {}]), { photos: 1, plans: 1, links: 1 }); });
test('Watch: one list of buttons, two layouts; the old one stays while our names are off or the person chose the side', async () => {
  const { readFileSync } = await import('node:fs'); const s = readFileSync('src/screens/Social.tsx', 'utf8'), o = readFileSync('src/components/OwnLook.tsx', 'utf8'), w = readFileSync('src/components/WatchButtons.tsx', 'utf8');
  assert.match(s, /const under = isOwnOn && !side;/); assert.match(s, /\{under \? null : <View style=\{\[s\.rail/); assert.match(s, /btns\.map\(/); assert.match(s, /<WatchButtons p=\{p\} list=\{btns\}/); assert.match(o, /setOwnLook\(\{ videoSide: v \}\)/);
  assert.match(w, /pass\.can \?/); assert.match(readFileSync('src/components/PostR72.tsx', 'utf8'), /if \(active && on && !of && !p\.mine && online\(\)\)/);      // passing on: only when the server says so, asked only for the video in view
});
