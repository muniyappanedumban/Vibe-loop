import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PORTAL, ageRows, appealReady, appealText, armText, canStart, latestAppeal, mayChange, movedText, movedWhy, needsWork, portalOn, refusedRows, rolesFor, verdict, type Test } from '../src/portalModel.ts';
import { WEB_HOOKS } from '../src/configHooks.ts';
const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8');
test('each part is OFF unless its own switch is exactly true, and is in the switch table', () => {
  for (const k of Object.keys(PORTAL) as (keyof typeof PORTAL)[]) { assert.equal(portalOn({ [PORTAL[k]]: 'true' }, k), false); assert.equal(portalOn(null, k), false); assert.equal(portalOn({ [PORTAL[k]]: true }, k), true); assert.ok(WEB_HOOKS.some(([h]) => h === PORTAL[k]), k); }
});
test('an appeal: the newest one for this ad counts', () => {
  const x = (id: string, at: number, status: string, target = 'c1') => ({ id, kind: 'campaign', target, status, at, note: null });
  const l = latestAppeal([x('a', 1, 'upheld'), x('b', 2, 'open'), x('c', 3, 'open', 'other')], 'campaign', 'c1')!; assert.equal(l.id, 'b'); assert.match(appealText(l), /being checked/);
  assert.equal(latestAppeal([], 'campaign', 'c1'), null); assert.equal(appealReady('too short'), false); assert.equal(appealReady('This is a mistake'), true);
});
test('A/B tests: small groups show no numbers and no winner', () => {
  const t = (n: number, significant = true): Test => ({ id: 'x', name: 'T', metric: 'click', status: 'running', leader: 'a', confidence: 0.97, significant, arms: [{ campaignId: 'a', reach: 900, conversions: 90, rate: 0.1 }, { campaignId: 'b', reach: n, conversions: 1, rate: 0.01 }] });
  assert.equal(armText(t(3).arms[1]), 'Fewer than 50 people so far'); assert.equal(verdict(t(3), i => i), 'Too early to say.'); assert.match(verdict(t(800), i => i), /^a is doing better \(97% sure\)/); assert.match(verdict(t(800, false), i => i), /No clear winner/);
  assert.equal(canStart('Test', ['a']), false); assert.equal(canStart('Test', ['a', 'b']), true);
});
test('team: only the owner touches admins, and nobody changes the owner', () => {
  assert.equal(mayChange('admin', 'admin'), false); assert.equal(mayChange('owner', 'admin'), true); assert.equal(mayChange('owner', 'owner'), false); assert.equal(mayChange('member', 'viewer'), false); assert.ok(!rolesFor('admin').some(([k]) => k === 'admin'));
});
test('people of unknown age are not listed', () => assert.deepEqual(ageRows({ reach: 100, byAge: { unknown: 30, '25-34': 40, '18-24': '<20' }, note: '' }), [['18-24', '<20'], ['25-34', 40]]));
test('the parts are on the right pages', () => {
  const p = read('../src/pages.tsx'); assert.match(p, /c\.status === 'rejected' && <AppealBox kind="campaign"/); assert.match(p, /cr\.status === 'rejected' && <AppealBox kind="creative"/); assert.match(p, /<AudienceReport id=\{c\.id\} \/>/);
  assert.match(read('../src/extra.tsx'), /<MemberRole /); assert.match(read('../src/workspace.tsx'), /seg\[0\] === 'ab-tests' && abTests\) body = <AbTests \/>/);
});

test('the app installs page reads the server\'s own field (appInstalls) and never turns a hidden number into 0', async () => {
  const s = (await import('node:fs')).readFileSync('src/extra.tsx', 'utf8'); assert.match(s, /const f = d\.appInstalls;/); assert.doesNotMatch(s, /(storeVisits|installs|firstOpens) \?\? 0/);
  assert.match((await import('node:fs')).readFileSync('../backend/app/routes_advertisers.py', 'utf8'), /"appInstalls": /);
});
test('policy centre, refunds and refused events', () => {
  assert.deepEqual(needsWork([{ status: 'rejected' }, { status: 'active' }, { status: 'changes' }]).length, 2);
  assert.equal(movedWhy({ kind: 'spend', campaignId: 'c', note: 'lead x1' }), ''); assert.equal(movedWhy({ kind: 'refund', campaignId: 'c', note: 'Invalid traffic' }), ': Invalid traffic'); assert.equal(movedWhy({ kind: 'topup' }), '—');
  assert.equal(movedText({ kind: 'refund' }), 'Refund'); assert.equal(movedText({ kind: 'toString' }), 'toString');
  assert.equal(movedText({ kind: 'adjust', note: 'Invoice corrected' }), 'Corrected by our team'); assert.equal(movedText({ kind: 'adjust', note: 'Gift from Hari Sweets' }), 'Gift of ad credit');
  assert.deepEqual(refusedRows({ total: null, byReason: {} }), []); assert.deepEqual(refusedRows(undefined), []);
  assert.deepEqual(refusedRows({ total: 130, byReason: { duplicate: 50, toString: 80 } }), [['Other', 80], ['Counted already', 50]]);
  const p = read('../src/pages.tsx'); assert.ok(p.includes('<NotCharged invalid={c.invalid} />') && p.includes('<Fresh of={c} reload={q.reload} />')); assert.match(read('../src/workspace.tsx'), /'policy' && appeals/);
});
