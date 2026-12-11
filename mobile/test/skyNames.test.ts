import { test } from 'node:test'; import assert from 'node:assert/strict';
import { skyName, SKY_NAMES, LEXICON, TERMS } from '../src/lib/lexicon';
// R190 names (owner 12 Dec): plain English while Skyline is ON; display only.
test('whole labels map to plain English', () => {
  assert.equal(skyName('Hub'), 'Home'); assert.equal(skyName('Drift'), 'Find'); assert.equal(skyName('You'), 'Me');
  assert.equal(skyName('Flicks'), 'Clips'); assert.equal(skyName('Adforge'), 'Ad Desk');
});
test('inside copy only coined words change; everyday words stay', () => {
  assert.equal(skyName('Share to Flicks'), 'Share to Clips');
  assert.equal(skyName('You have 3 Updates'), 'You have 3 Updates');
  assert.equal(skyName('Glow'), 'Glow');   // the app's name is not touched
});
test('no other platform section names among the new names', () => {
  const banned = /^(Reels?|Stories|Story|Explore|Shorts|Snaps?|Feed|For You|Spaces|Duets?|Streaks?|Highlights|Discover|Status|Communities|Threads)$/;
  for (const v of Object.values(SKY_NAMES)) assert.doesNotMatch(v, banned, v);
  void LEXICON; void TERMS;
});
