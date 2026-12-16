import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { NEEDS, allKeys, onNow, ruleOf, waitsFor, whoLine, whoOf, whoProblem } from '../src/newParts.ts';
test('every switch on the card exists on the server, once', () => {
  const inv = JSON.parse(readFileSync(new URL('../../backend/app/data/feature_inventory.json', import.meta.url), 'utf8')); const has = (k: string) => k in inv || k in (inv.features ?? {});
  assert.deepEqual(allKeys.filter(k => !has(k)), []); assert.equal(new Set(allKeys).size, allKeys.length); assert.ok(Object.keys(NEEDS).every(k => allKeys.includes(k)));
});
test('what is on, and what waits for another switch', () => {
  const rows = [{ id: 'savedPay', switchOn: false, name: 'Saved ways to pay' }, { id: 'autoRenew', switchOn: true }, { id: 'feed', switchOn: true }];
  assert.deepEqual(onNow(rows), ['autoRenew']); assert.equal(waitsFor('autoRenew', rows), 'Saved ways to pay'); assert.equal(waitsFor('savedPay', rows), null);
});
test('who may use it: a form that says everyone leaves no rule, and what it does not show stays', () => {
  const all = whoOf({}, ['plan_a']); assert.deepEqual(ruleOf(all, {}), {}); assert.equal(whoLine({}), 'Everyone'); assert.equal(whoProblem(all), null);
  const r = ruleOf({ ...all, minAge: '18', groups: { ...all.groups, freePlan: false }, plans: { plan_a: false }, phones: { android: true, ios: false, web: false }, cities: 'Chennai, chennai , Madurai' }, { userOff: true, notCities: ['delhi'] });
  assert.deepEqual(r, { userOff: true, notCities: ['delhi'], minAge: 18, audience: { freePlan: false }, plans: { plan_a: false }, platforms: ['android'], cities: ['chennai', 'madurai'] });
  assert.deepEqual(ruleOf(whoOf(r, ['plan_a']), r), r); assert.ok(whoLine(r).startsWith('18 and over, not free plan'));
  assert.ok(whoProblem({ ...all, minAge: '9' })); assert.ok(whoProblem({ ...all, phones: {} })); assert.ok(whoProblem({ ...all, groups: { ...all.groups, freePlan: false, paidPlan: false } }));
});
