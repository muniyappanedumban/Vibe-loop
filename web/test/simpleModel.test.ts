import { test } from 'node:test'; import assert from 'node:assert/strict';
import { between, costs, fiveParts, firstFormProblem, found, pickOne, rulesBody, rulesProblem, simpleOn, toForm, webPlaces } from '../src/simpleModel.ts';
test('off unless exactly true', () => { assert.equal(simpleOn({ 'adworks.simple': 1 }), false); assert.equal(simpleOn(null), false); assert.equal(simpleOn({ 'adworks.simple': true }), true); });
test('five parts, and nothing is lost', () => {
  const g = fiveParts([['/', 'Overview'], ['/billing', 'Billing'], ['/campaigns', 'Campaigns'], ['/leads', 'Leads'], ['/analytics', 'Reports'], ['/new-page', 'New'], ['/settings', 'Settings']]);
  assert.deepEqual(g.map(x => x[0]), ['Home', 'Ads', 'Customers', 'Results', 'Money', 'Help and settings']); assert.deepEqual(g.at(-1)![1].map(x => x[0]), ['/new-page', '/settings']); assert.equal(g.flatMap(x => x[1]).length, 7);
});
test('the first form asks name, phone, town and e-mail only', () => {
  const f = { businessName: 'Sri Mess', email: 'a@b.in', phone: '9876543210' }; assert.equal(firstFormProblem(f, 'Hosur', '+919876543210'), null);
  assert.match(firstFormProblem({ ...f, phone: '' }, 'Hosur', '')!, /mobile/); assert.match(firstFormProblem(f, ' ', '+919876543210')!, /town/); assert.match(firstFormProblem({ ...f, businessName: 'x' }, 'Hosur', '+91')!, /business/);
});
test('own dates, either way round, both days included', () => {
  const d = ['2026-12-01', '2026-12-02', '2026-12-03'].map(day => ({ day, impressions: 1, clicks: 1, spend: 1 }));
  assert.equal(between(d, '2026-12-02', '').length, 2); assert.equal(between(d, '2026-12-03', '2026-12-02').length, 2); assert.equal(between(d, '', '').length, 3);
});
test('a cost with nothing to divide by is not zero', () => { assert.deepEqual(costs({ impressions: 0, clicks: 0, spend: 0 }), { click: null, thousand: null }); assert.deepEqual(costs({ impressions: 2000, clicks: 4, spend: 1000 }), { click: 250, thousand: 500 }); });
test('choosing', () => { assert.deepEqual(pickOne(['a'], 'b', 1), ['b']); assert.deepEqual(pickOne(['a'], 'a', 1), []); assert.deepEqual(pickOne(['a', 'b'], 'c', 2), ['a', 'b']); assert.equal(found([{ id: '1', name: 'Ghee Dosa' }], 'dosa').length, 1); });
test('only the website places staff opened are offered, in reading order', () => {
  assert.deepEqual(webPlaces({ web_watch: true, web_landing: true, web_trending: false, other: true }).map(x => x[0]), ['web_landing', 'web_watch']); assert.deepEqual([webPlaces(null), webPlaces({})], [[], []]);
});
test('saving the rules keeps what the card does not show', () => {
  const saved = { on: { budgetGuard: true }, resting: null, webOpen: {}, webFits: true, weather: 'rain', guardPct: 40, pincodes: ['600001'], webSlots: ['web_watch'] }; const f = { ...toForm(saved), stopCpc: '4.5' };
  assert.deepEqual(rulesBody(saved, f), { weather: 'rain', guardPct: 40, stopCpc: 450, pincodes: ['600001'], districts: [], salaryWeek: false, festivalBoost: false, webSlots: ['web_watch'], pack: null, matchMode: null, holdoutPct: null, repeatOnly: false, keywords: [], negatives: [], rivals: [] });
  const more = { ...saved, pack: 'south', matchMode: 'pause', holdoutPct: 15, repeatOnly: true, keywords: ['cake'], negatives: ['free'], rivals: ['a1'], shelfStore: 's1' }; const back = rulesBody(more, toForm(more)) as typeof more;
  for (const k of ['pack', 'matchMode', 'holdoutPct', 'repeatOnly', 'keywords', 'negatives', 'rivals', 'shelfStore', 'weather'] as const) assert.deepEqual(back[k], more[k], k);      // opened and saved again: nothing is lost
  assert.equal(rulesProblem(f), null); assert.ok(rulesProblem({ ...f, guardPct: '2' })); assert.ok(rulesProblem({ ...f, pincodes: '60001' })); assert.ok(rulesProblem({ ...f, stopCpc: '0.5' }));
});
