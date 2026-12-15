import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as W from '../src/adToolsModel.ts';
import { mayOpen } from '../src/roleMenu.ts';
test('the same rules as the app: times, offer line, reasons', () => {
  assert.equal(W.postTime('2027-01-05'), Date.parse('2027-01-05T10:00:00+05:30')); const s = { step: 'greeting', daysBefore: 0, date: '2027-01-05', sells: false, past: false } as const;
  assert.ok(W.canPlan(s, 30, Date.parse('2026-12-16T09:00:00+05:30')) && !W.canPlan(s, 14, Date.parse('2026-12-16T09:00:00+05:30'))); assert.equal(W.stepWords(s, 'Pongal'), 'Happy Pongal from all of us!');
  const o = { what: 'Ghee dosa', price: '₹60', until: 'today, 6 pm' }; assert.equal(W.offerLine(o), 'Ghee dosa ₹60. Until today, 6 pm'); assert.equal(W.offerWords(o).length, 2); assert.match(W.offerProblem({ ...o, price: '0' }, true)!, /price/); assert.equal(W.offerProblem(o, true), null);
  assert.equal(W.peopleText({ people: null, days: 3, most: 1, problems: [], why: 'few' }), null); assert.match(W.noReach('few'), /1,000/);
});
test('no leader without enough views', () => {
  const v = (key: 'A' | 'B', views: number | null, taps: number | null) => ({ id: key, key, title: key, live: true, views, taps }); const t = { status: 'running', day: 1, days: 5, need: 1000, enough: false, ahead: null, use: null, versions: [v('A', null, null), v('B', null, null)] } as W.Test;
  assert.match(W.testText(t), /Not enough views/); assert.equal(W.tapsText(t.versions[0]), null); assert.equal(W.testText({ ...t, enough: true, ahead: 'A' }), 'A is ahead.');
});
test('a role that only reads opens neither maker', () => { assert.equal(mayOpen(['campaigns.read'], '/offer'), false); assert.equal(mayOpen(['campaigns.write'], '/festivals'), true); });
