import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { shouldAsk, pointFor, sendPoint, locationNotice } from '../src/lib/locationConsent.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const day = 86_400_000, now = Date.UTC(2026, 11, 3);
test('asks only when on, undecided, and not "Not now" in the last 30 days', () => {
  assert.equal(shouldAsk(false, { choice: null }, null, now), false);
  assert.equal(shouldAsk(true, null, null, now), false);
  assert.equal(shouldAsk(true, { choice: 'none' }, null, now), false);
  assert.equal(shouldAsk(true, { choice: 'approx' }, null, now), false);
  assert.equal(shouldAsk(true, { choice: null }, null, now), true);
  assert.equal(shouldAsk(true, { choice: null }, now - 29 * day, now), false);
  assert.equal(shouldAsk(true, { choice: null }, now - 31 * day, now), true);
});
test('nothing is sent without a yes; approximate is about 1 km; precise needs both the choice and the phone', () => {
  assert.equal(pointFor(null, 12.12345, 78.16789, 8, true), null); assert.equal(pointFor('none', 12.1, 78.1, 8, true), null);
  assert.deepEqual(pointFor('approx', 12.12345, 78.16789, 8, true), { lat: 12.12, lng: 78.17, accuracyM: 1000 });
  assert.deepEqual(pointFor('precise', 12.12345, 78.16789, 8.4, true), { lat: 12.12345, lng: 78.16789, accuracyM: 8 });
  assert.deepEqual(pointFor('precise', 12.12345, 78.16789, 8, false), { lat: 12.12, lng: 78.17, accuracyM: 1000 });
  assert.equal(pointFor('approx', NaN, 1, 1, true), null); assert.equal(pointFor('approx', 91, 1, 1, true), null);
});
test('the notice says it is for ads, how exact, how to turn it off, and never in Hush; Precise only where it is open', () => { for (const w of [/ads and offers near you/, /about 1 km/, /turn it off any time in Settings/, /never use it in Hush/]) for (const p of [true, false]) assert.match(locationNotice(p), w); assert.match(locationNotice(true), /exact spot/); assert.doesNotMatch(locationNotice(true), /places/); /* the server uses it for ads only (vibeloop5) */ assert.doesNotMatch(locationNotice(false), /[Pp]recise|exact/); });
test('the host is strictly gated, asks with our words before the phone, and sends only after a yes', () => {
  const s = __RFS(new URL('../src/components/LocationConsentHost.tsx', import.meta.url), 'utf8');
  assert.match(s, /location_consent === true/); assert.match(s, /locationNotice\(precise\)/);
  const put = s.indexOf("'PUT', '/me/location-consent'"), req = s.indexOf("askPlace(require('expo-location'))"); assert.ok(put > 0 && req > put, 'our choice is recorded before the phone prompt');
  assert.match(s, /Not now/); assert.match(s, /Don’t use my location/); assert.match(s, /setAsk\(null\); setErr\(null\);/); assert.doesNotMatch(s, /catch \{\}/);
  assert.match(__RFS(new URL('../App.tsx', import.meta.url), 'utf8'), /<LocationConsentHost \/>/);
});
const run = async (switchAt: string | null, choice: any = 'precise', granted = true) => { let me = 'A'; const sent: any[] = []; const step = (n: string) => { if (n === switchAt) me = 'B'; };
  const ok = await sendPoint({ choice, mine: () => me === 'A', permission: async () => { step('permission'); return { granted, precise: true }; }, position: async () => { step('position'); return { lat: 12.12345, lng: 78.16789, accuracyM: 8 }; }, post: async p => { sent.push(p); } }); return [ok, sent.length]; };
test('an account switch while the phone is being asked or the spot is being read: nothing is sent', async () => {
  assert.deepEqual(await run(null), [true, 1]); assert.deepEqual(await run('permission'), [false, 0]); assert.deepEqual(await run('position'), [false, 0]);
});
test('no yes, or the phone says no: nothing is sent', async () => { assert.deepEqual(await run(null, 'none'), [false, 0]); assert.deepEqual(await run(null, null), [false, 0]); assert.deepEqual(await run(null, 'precise', false), [false, 0]); });
test('it can really be turned off in Settings, also after the feature is; without location_precise only about 1 km is ever sent', () => {
  const h = __RFS(new URL('../src/components/LocationConsentHost.tsx', import.meta.url), 'utf8'); assert.match(__RFS(new URL('../src/screens/System.tsx', import.meta.url), 'utf8'), /<LocationChoiceCard \/>/);
  assert.match(h, /\['none', 'Off'\]/); assert.match(h, /wanted === 'precise' && !exactOpen\(\) \? 'approx' : wanted/); assert.match(h, /\{precise \? <Btn kind="ghost" title="Precise"/);
});
