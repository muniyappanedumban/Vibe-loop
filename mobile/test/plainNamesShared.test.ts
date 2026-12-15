// One list of plain names for the app, the admin panel, the Ads website and the landing site: backend/app/data/plain_names.json.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { OWN_NAMES } from '../src/lib/ownLook.ts';
import { SKY_NAMES, SKY_IN_TEXT, skyName } from '../src/lib/lexicon.ts';

test('the app copy equals the shared list', () => {
  const shared = JSON.parse(readFileSync('../backend/app/data/plain_names.json', 'utf8'));
  assert.deepEqual(shared.names, SKY_NAMES); assert.deepEqual(shared.inText, SKY_IN_TEXT); assert.deepEqual(shared.own.map((r: any) => ({ ...r })), OWN_NAMES);
});
test('the three web helpers are one file, and they swap whole words only', async () => {
  const a = readFileSync('../admin/src/plainNames.ts', 'utf8');
  assert.equal(readFileSync('../web/src/plainNames.ts', 'utf8'), a); assert.equal(readFileSync('../landing/src/lib/plainNames.ts', 'utf8'), a);
  const { plainText } = await import('../../admin/src/plainNames.ts');
  const L = { names: SKY_NAMES, inText: SKY_IN_TEXT };
  assert.equal(plainText('Blinks', L), 'Stories'); assert.equal(plainText(' My Stash ', L), ' My Shop ');
  for (const plain of ['Updates', 'You', 'Rename', 'Stream', 'Mix']) assert.equal(plainText(plain, L), plain);      // everyday words in a table cell or on a button stay
  assert.equal(plainText('Only Fans you approve can see your Blinks.', L), 'Only Followers you approve can see your Stories.');
  assert.equal(plainText('Updates to your order', L), 'Updates to your order');      // an everyday word changes only as a whole label
  assert.equal(plainText('VibeLink codes', L), 'Circuit Mode codes'); assert.equal(plainText('Fansite', L), 'Fansite');
  assert.equal(plainText('Open Adforge', L), skyName('Open Adforge'));
});
test('swapping twice changes nothing more (the page watcher may meet its own output)', async () => {
  const { plainText } = await import('../../admin/src/plainNames.ts'); const L = { names: SKY_NAMES, inText: SKY_IN_TEXT };
  for (const s of [...Object.keys(SKY_NAMES), 'Fans tip creators directly', 'Sponsored post on Glow feed, Explore, Flicks or Blinks.']) { const once = plainText(s, L); assert.equal(plainText(once, L), once, s); }
});
