import test from 'node:test';
import assert from 'node:assert/strict';
import { audienceWords, canStart, result, samePages, siteCode, toFix, type Test } from '../src/lib/adSame.ts';
import * as web from '../../web/src/measureModel.ts';
const yes = () => true;
test('nothing shows until the one switch is on, then each page keeps its own', () => {
  assert.deepEqual(samePages({ siteCheck: true }, yes), []); assert.deepEqual(samePages({ adsSamePages: true }, yes), ['audiences', 'packages', 'installs', 'archived']);
  assert.deepEqual(samePages({ adsSamePages: true, 'adworks.audiences': false, 'adworks.installs': false, siteCheck: true, 'adworks.abTests': true }, yes), ['packages', 'ab-tests', 'website-check', 'archived']); assert.deepEqual(samePages({ adsSamePages: true }, () => false), []);
});
test('a test says only what it knows', () => {
  const t = (x: Partial<Test>): Test => ({ id: 't', name: 'T', status: 'running', leader: 'a', confidence: 0.969, significant: true, arms: [{ campaignId: 'a', reach: 90, conversions: 9, rate: 0.1 }, { campaignId: 'b', reach: 80, conversions: 2, rate: 0.02 }], ...x });
  assert.deepEqual(result(t({})), { say: 'leader', id: 'a', sure: 96 }); assert.equal(result(t({ significant: false })).say, 'none'); assert.equal(result(t({ arms: [{ campaignId: 'a', reach: null, conversions: null, rate: 0 }] })).say, 'early');
  assert.ok(canStart('ab', ['1', '2']) && !canStart('a', ['1', '2']) && !canStart('ab', ['1']) && !canStart('ab', ['1', '2', '3', '4', '5']));
});
test('the website code is the same on both sides', () => { assert.equal(siteCode('https://a.in/', 'px_abcd'), web.siteCode('https://a.in/', 'px_abcd')); assert.equal(siteCode('https://a.in', 'px_"><script>'), ''); });
test('audiences in words, campaigns to fix', () => { assert.deepEqual(audienceWords({ countries: ['IN'], interests: ['Food', 'Art'], age: { min: 25, max: 40 }, adultsOnly: true }), ['Food, Art', '25 to 40', '18+']); assert.deepEqual(audienceWords({}), []); assert.equal(toFix([{ status: 'rejected' }, { status: 'active' }, { status: 'changes' }]).length, 2); });
