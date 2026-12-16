// The media player everywhere: queue, kept place, timer, sizes, calls, files from outside, RAJI.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as P from '../src/lib/playing.ts';

const it = (k: string): P.Item => ({ key: k, uri: k, title: k, kind: 'video' });
const L = [it('a'), it('b'), it('c')]; const cfg: P.PlayerCfg = { everywhere: true, background: true, window: true, openWith: true, calls: true, next: true, raji: true, limits: { maxHeight: 1080, resumeDays: 90 } };
test('next and previous walk the list and stop at its ends', () => {
  let q = P.start(L[1], L); assert.equal(P.now(q)?.key, 'b'); q = P.next(q); assert.equal(P.now(q)?.key, 'c'); assert.equal(P.next(q), q);
  assert.deepEqual(P.previous(q, 20), { q, restart: true }); assert.equal(P.now(P.previous(q, 1).q)?.key, 'b'); assert.equal(P.previous(P.start(L[0], L), 1).restart, true);
  assert.deepEqual(P.start(it('x'), L).items.length, 1); assert.equal(P.now(P.EMPTY), null);
});
test('a place is kept in the middle, not at the start or the end, and gets old', () => {
  const t = 1e12, day = 86_400_000; let p = P.keepPlace({}, 'a', 2535, 7440, t, 90); assert.equal(P.placeOf(p, 'a', t, 90), 2535); assert.equal(P.placeOf(p, 'a', t + 91 * day, 90), 0);
  assert.deepEqual(P.keepPlace(p, 'a', 7420, 7440, t, 90), {}); assert.deepEqual(P.keepPlace({}, 'a', 5, 7440, t, 90), {});
  assert.equal(P.placeOf(P.keepPlace({}, 's', 15, 20, t, 90), 's', t, 90), 15);      // a 20 second video: only the last second counts as the end
  for (let i = 0; i < 130; i++) p = P.keepPlace(p, 'k' + i, 60, 600, t + i, 90); assert.equal(Object.keys(p).length, P.MAX_PLACES); assert.ok(p.k129 && !p.k0);
  assert.deepEqual(P.cleanPlaces({ a: [1, 2, 3], b: ['x', 1, 2], c: 5 }), { a: [1, 2, 3] }); assert.deepEqual(P.cleanPlaces('x'), {});
});
test('stop timer', () => { assert.equal(P.due({ at: 5 }, 5), true); assert.equal(P.due('end', 9), false); assert.equal(P.due(null, 9), false); assert.equal(P.minutesLeft({ at: 61_000 }, 0), 2); });
test('picture size: the admin\'s highest, Wi-Fi only and low battery', () => {
  const all = ['240p', '480p', '720p', '1080p'], c = { maxHeight: 1080, wifiHd: true, wifi: true, low: false };
  assert.equal(P.sizeFor('auto', all, c), 'auto'); assert.equal(P.sizeFor('auto', all, { ...c, wifi: false }), '480p'); assert.equal(P.sizeFor('auto', all, { ...c, low: true }), '480p');
  assert.equal(P.sizeFor('1080p', all, { ...c, maxHeight: 720 }), '720p'); assert.equal(P.sizeFor('720p', all, { ...c, wifi: false }), '720p'); assert.equal(P.sizeFor('720p', [], c), 'auto');
});
test('in a call it plays only when the admin and the person allow it', () => {
  assert.equal(P.mayPlay(cfg, P.PREFS, false), true); assert.equal(P.mayPlay(cfg, P.PREFS, true), false); assert.equal(P.mayPlay(cfg, { ...P.PREFS, calls: true }, true), true); assert.equal(P.mayPlay({ ...cfg, calls: false }, { ...P.PREFS, calls: true }, true), false);
});
test('files from outside, and nothing else', () => {
  assert.equal(P.fromOutside('content://media/external/video/media/1000000025')?.title, '');      // a number is not a name
  assert.deepEqual(P.fromOutside('file:///sdcard/Movies/night_train.mp4'), { key: 'phone:file:///sdcard/Movies/night_train.mp4', uri: 'file:///sdcard/Movies/night_train.mp4', title: 'night train', kind: 'video', phone: true });
  assert.equal(P.fromOutside('content://media/external/audio/rain.mp3')?.kind, 'audio'); assert.equal(P.fromOutside('https://x.y/a.mp4'), null); assert.equal(P.fromOutside('loopvib://open/Home'), null); assert.equal(P.fromOutside(null), null);
  assert.ok(P.fromOutside('content://x/%E0%A4%A'));      // a broken name still opens
});
test('RAJI: only known actions, only with the person\'s own switch', () => {
  const p = { ...P.PREFS, raji: true }; assert.equal(P.askOf(cfg, P.PREFS, { do: 'pause' }), null); assert.deepEqual(P.askOf(cfg, p, { do: 'pause' }), { do: 'pause' }); assert.equal(P.askOf(null, p, { do: 'pause' }), null);
  assert.equal(P.askOf(cfg, p, { do: 'delete' }), null); assert.equal(P.askOf(cfg, p, { stopIn: 9999 }), null); assert.deepEqual(P.askOf(cfg, p, { stopIn: 30 }), { stopIn: 30 }); assert.deepEqual(P.askOf(cfg, p, { tone: 'bass' }), { tone: 'bass' });
});
test('a private video is marked and has no title; the key leaves out the signed part; beside a call it is quiet', () => {
  assert.deepEqual(P.outside('https://x/a.mp4?sig=1', 'Goa'), { key: 'https://x/a.mp4', uri: 'https://x/a.mp4?sig=1', title: 'Goa', kind: 'video' });
  assert.equal(P.outside('a.mp4', 'x', false, 'p1').post, 'p1'); assert.equal(P.outside('a.mp4', 'x', true, 'p1').post, undefined);
  const h = P.outside('https://x/a.mp4?sig=2', 'Goa', true); assert.equal(h.hush, true); assert.equal(h.title, '');
  assert.equal(P.levelOf(1, false, null), 1); assert.equal(P.levelOf(1, true, null), 0.4); assert.equal(P.levelOf(1, true, 0.7), 0.7); assert.equal(P.levelOf(0.1, true, 1), 0.1);
});

test('Videos: hiding and double tap need the admin and the person, and the admin sets the seconds', () => {
  assert.deepEqual(P.videosFor(null, P.PREFS), { clean: false, tapPause: false, ms: 2000 }); assert.deepEqual(P.videosFor(cfg, P.PREFS), { clean: false, tapPause: false, ms: 2000 });
  const on = { ...cfg, clean: true, tapPause: true, limits: { ...cfg.limits, hideSec: 4 } }; assert.deepEqual(P.videosFor(on, P.PREFS), { clean: true, tapPause: true, ms: 4000 });
  assert.deepEqual(P.videosFor({ ...on, limits: { ...cfg.limits, hideSec: 99 } }, { ...P.PREFS, clean: false, tapPause: false }), { clean: false, tapPause: false, ms: 10000 });
  assert.equal(P.cleanPrefs({ background: false }).clean, true);      // a phone that saved its choices before these two existed
});
