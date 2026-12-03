import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AdSeen, onScreen, seenOf } from '../src/lib/adSeen';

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
