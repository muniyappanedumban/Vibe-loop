import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AdSeen, onScreen, seenOf } from '../src/lib/adSeen';
import { atEdge, AWAY_MS, backSoon, GLANCE, SLIP } from '../src/lib/adSlip';

test('an ad counts as shown only when half of it is on the screen', () => {
  assert.equal(onScreen(900, 300, 800), false); assert.equal(onScreen(700, 300, 800), false); assert.equal(onScreen(650, 300, 800), true);
  assert.equal(onScreen(-200, 300, 800), false); assert.equal(onScreen(-300, 2000, 800), true); assert.equal(onScreen(0, 0, 800), false);
});
test('built but never reached: nothing is reported, not even when it goes away', () => { const a = new AdSeen(); assert.deepEqual(a.look(false, 0), []); assert.deepEqual(a.look(false, 9000), []); assert.deepEqual(a.leave(), []); });
test('impression once; a view needs 2 seconds without a break', () => {
  const a = new AdSeen(); assert.deepEqual(a.look(true, 0), ['impression']); assert.deepEqual(a.look(true, 1500), []); a.look(false, 1600);
  assert.deepEqual(a.look(true, 2500), []); assert.deepEqual(a.look(true, 4400), []); assert.deepEqual(a.look(true, 4500), ['view']); assert.deepEqual(a.look(true, 9000), []);
});
test('watched to the end: complete once, after the view, and no skip', () => {
  const a = new AdSeen(); a.look(true, 0); assert.deepEqual(a.end(), []); assert.deepEqual(a.look(true, 2000), ['view', 'complete']); assert.deepEqual(a.end(), []); assert.deepEqual(a.leave(), []);
});
test('moved on before the end: skip once; opening the link is not a skip', () => {
  const a = new AdSeen(); a.look(true, 0); assert.deepEqual(a.leave(), ['skip']); assert.deepEqual(a.leave(), []);
  const b = new AdSeen(); b.look(true, 0); b.clicked(); assert.deepEqual(b.leave(), []); b.look(true, 2000); assert.deepEqual(b.end(), ['complete']);   // came back and watched it all
});
test('the list says which full-screen ad is in view, and a Blink ad video may finish', () => {
  const s = readFileSync('src/screens/Social.tsx', 'utf8'); assert.match(s, /place="flicks" active=\{activeId === p0\.id\}/); assert.match(s, /adStay\(blinkAd\)\)/);
});
test('events go one after another, and an ad nobody saw is fetched again before its token ends', () => {
  const s = readFileSync('src/components/Sponsored.tsx', 'utf8'); assert.match(s, /sent = sent\.then\(\(\) => call\(/); assert.match(s, /if \(!used\.has\(ad\)\) setAgain/); assert.match(s, /FRESH_MS = 50 \* 60_000/);
});
test('an ad whose page is built again is not reported again, and its time away is not watching time', () => {
  const ad = {}; const a = seenOf(ad); assert.deepEqual(a.look(true, 0), ['impression']);
  const b = seenOf(ad); assert.deepEqual(b.look(true, 9000), []); assert.deepEqual(b.look(true, 11_000), ['view']); assert.deepEqual(seenOf(ad).look(true, 20_000), []);
  assert.deepEqual(seenOf({}).look(true, 0), ['impression']); assert.match(readFileSync('src/components/Sponsored.tsx', 'utf8'), /seen\.current = seenOf\(ad\)/);
});
test('a tap faster than the next look: the impression goes first, and only once', () => {
  const a = new AdSeen(); assert.deepEqual(a.clicked(), ['impression', 'click']); assert.deepEqual(a.look(true, 0), []); assert.deepEqual(a.clicked(), []);      // a second tap opens the page again and is not reported again
  const b = new AdSeen(); b.look(true, 0); assert.deepEqual(b.clicked(), ['click']);
});
test('paid by attention: a glance reports nothing; after the time it counts once, and the view never comes before it', () => {
  const a = new AdSeen(); assert.deepEqual(a.look(true, 0, 1000), []); a.look(false, 600); assert.deepEqual(a.look(true, 5000, 1000), []); assert.deepEqual(a.look(true, 6000, 1000), ['impression']); assert.equal(a.age(6000), 6000); assert.deepEqual(a.look(true, 7000, 1000), ['view']);
  const b = new AdSeen(); b.look(true, 0, 5000); assert.deepEqual(b.look(true, 3000, 5000), []); assert.deepEqual(b.look(true, 5000, 5000), ['impression', 'view']); const c = new AdSeen(); c.look(true, 0, 3000); assert.deepEqual(c.clicked(), ['impression', 'click']);      // a tap proves it was seen
});
test('a slip of the finger: told when the person is back, or after five seconds', async () => {
  const run = (steps: [number, boolean][]) => new Promise<number | null>(done => { let t = 0, here = true, look = () => {}; backSoon({ here: () => here, onChange: f => { look = f; return () => {}; }, now: () => t }, done); for (const [at, h] of steps) { t = at; here = h; look(); } });
  assert.equal(await run([[100, false], [900, true]]), 900); assert.equal(await run([[100, false], [AWAY_MS + 1, false]]), null); assert.equal(await run([[AWAY_MS, true]]), null);      // never left: the tap was meant for this page
  assert.equal(await run([[100, false], [20_000, true]]), null); assert.equal(atEdge(5, 360), true); assert.equal(atEdge(180, 360), false); assert.equal(atEdge(null, 360), false);
});
test('not counted by the server: the showing is reported again when the ad stays, and a real tap after a slip counts', () => {
  const a = new AdSeen(); a.look(true, 0, 1000); assert.deepEqual(a.look(true, 1000, 1000), ['impression']); a.notShown(); assert.deepEqual(a.look(true, 1500, 1000), []); assert.deepEqual(a.look(true, 2500, 1000), ['impression']); assert.deepEqual(a.look(true, 3500, 1000), ['view']); assert.equal(a.age(3500), 3500);
  const b = new AdSeen(); b.look(true, 0, 1000); assert.deepEqual(b.clicked(), ['impression', 'click']); b.notShown(); b.notMeant(); assert.deepEqual(b.look(true, 500, 1000), []); assert.deepEqual(b.look(true, 1500, 1000), ['impression']); assert.deepEqual(b.clicked(), ['click']); assert.deepEqual(b.clicked(), []);
  assert.deepEqual([GLANCE, SLIP], ['only scrolled past', 'a tap by mistake']);      // the server's words (backend/tests/test_handy_live.py)
});
