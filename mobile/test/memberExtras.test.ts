import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { lengths, termsReady } from '../src/lib/members';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('a longer time never costs more than paying each month; empty is not offered', () => {
  assert.deepEqual(termsReady('250', '', 9_900), { ok: true, body: { m3: 25_000, y1: null } }); assert.deepEqual(termsReady('298', '', 9_900), { ok: false, which: 'm3', most: 29_700 }); assert.deepEqual(termsReady('', 'abc', 9_900), { ok: false, which: 'y1', most: 118_800 }); assert.deepEqual(termsReady('', '', 9_900), { ok: true, body: { m3: null, y1: null } }); });
test('30 days stands first and once', () => assert.deepEqual(lengths({ price: 9_900, terms: [{ days: 30, price: 1 }, { days: 90, price: 25_000 }] }), [{ days: 30, price: 9_900 }, { days: 90, price: 25_000 }]));
test('off: one Join button that sends only the tier, as before', () => { const s = __RFS(new URL('../src/components/MemberExtras.tsx', import.meta.url), 'utf8');
  assert.match(s, /terms \|\| gifts \? \{ days: l\.days, amount: l\.price \} : \{\}/); assert.match(s, /\[k\] === true/); assert.match(__RFS(new URL('../src/screens/Memberships.tsx', import.meta.url), 'utf8'), /<JoinOrGive .*<TierTerms|<TierTerms[\s\S]*<JoinOrGive/); });
