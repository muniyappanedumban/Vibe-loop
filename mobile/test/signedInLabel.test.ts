import test from 'node:test';
import assert from 'node:assert/strict';
import { signedInLabel } from '../src/lib/signedInLabel';
test('sync card never says "null": @ID first, then email, then a neutral word', () => {
  assert.equal(signedInLabel('@riya.makes', null), 'Signed in · @riya.makes');
  assert.equal(signedInLabel(null, 'a@b.co'), 'Signed in · a@b.co');
  assert.equal(signedInLabel(undefined, null), 'Signed in · your account');
});
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('the server address shows only in developer builds', () => {
  assert.match(__RFS('src/screens/Extras.tsx', 'utf8'), /\$\{__DEV__ \? ss\.apiUrl \+ ' · ' : ''\}/);
});
test('Our Apps: the list of one account is never shown to the next, also when its answer comes late', () => {
  const s = __RFS('src/components/OurApps.tsx', 'utf8'); assert.match(s, /onLeave\(\(\) => \{ cache = null; \}\)/); assert.match(s, /if \(!same\(who\)\) return; cache =/);
});
