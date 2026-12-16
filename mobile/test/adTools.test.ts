import { test } from 'node:test';
import assert from 'node:assert/strict';
import { awayText, canPlan, dateText, DESIGNS, noReach, offerLine, offerProblem, offerWords, peopleText, postTime, priceOf, priceText, reachBody, stepWords, tapsText, testText, untilChoices, type FestStep, type Reach, type Test } from '../src/lib/adTools.ts';

const ist = (s: string) => Date.parse(s + '+05:30'); const step = (x: Partial<FestStep>): FestStep => ({ step: 'show', daysBefore: 10, date: '2027-01-05', sells: true, past: false, ...x });
test('a festival post goes out at 10 in the morning in India, and only inside the days the admin allows', () => {
  assert.equal(postTime('2027-01-05'), ist('2027-01-05T10:00:00')); const now = ist('2026-12-16T09:00:00');
  assert.ok(canPlan(step({}), 30, now)); assert.ok(!canPlan(step({}), 14, now)); assert.ok(!canPlan(step({ past: true }), 30, now)); assert.ok(!canPlan(step({}), 30, ist('2027-01-05T09:55:00')));
  assert.equal(dateText('2027-01-26'), '26 January'); assert.deepEqual([0, 1, 9, 28, 90].map(awayText), ['Today', 'Tomorrow', 'In 9 days', 'In 4 weeks', 'In 3 months']);
});
test('the greeting sells nothing', () => { const w = stepWords(step({ step: 'greeting', daysBefore: 0, sells: false }), 'Pongal'); assert.equal(w, 'Happy Pongal from all of us!'); assert.ok(!/₹|order|offer|buy|message/i.test(w)); });
test('an offer needs a photo, a name and a real price; every place says the same line', () => {
  const o = { what: 'Ghee dosa', price: '60', until: '16 December, 6 pm' };
  assert.match(offerProblem(o, false)!, /photo/); assert.match(offerProblem({ ...o, what: 'a' }, true)!, /what/); for (const p of ['', '0', 'abc', '-5', '1.234']) assert.match(offerProblem({ ...o, price: p }, true)!, /price/); assert.equal(offerProblem(o, true), null);
  assert.equal(offerLine(o), 'Ghee dosa ₹60. Until 16 December, 6 pm'); assert.equal(offerLine({ ...o, until: '' }), 'Ghee dosa ₹60'); assert.equal(priceOf('₹1,250'), 1250); assert.equal(priceText(1250), '₹1,250'); assert.equal(priceText(99.5), '₹99.50');
  assert.equal(DESIGNS.length, 12); assert.equal(new Set(DESIGNS.map(d => d.key)).size, 12); for (const d of DESIGNS) { const w = offerWords(o, d); assert.equal(w.length, 2); assert.ok(w.every(x => x.y! > 0.05 && x.y! < 0.95)); }
});
test('an end that has passed is never offered', () => {
  assert.deepEqual(untilChoices(ist('2026-12-16T13:00:00')).map(x => x.label), ['Today, 6 pm', 'Today, 10 pm', 'Tomorrow, 10 pm', 'Sunday, 10 pm']); assert.deepEqual(untilChoices(ist('2026-12-16T17:45:00')).map(x => x.label)[0], 'Today, 10 pm');
  assert.ok(untilChoices(ist('2026-12-16T13:00:00')).every(x => !/today|tomorrow|sunday/i.test(x.text))); assert.equal(untilChoices(ist('2026-12-16T13:00:00'))[2].text, '17 December, 10 pm');
  assert.equal(untilChoices(ist('2026-12-16T13:00:00')).at(-1)!.at, ist('2026-12-20T22:00:00')); assert.ok(!untilChoices(ist('2026-12-20T13:00:00')).some(x => /Sunday/.test(x.label)));
});
test('the estimate is a range or a reason', () => {
  const r: Reach = { people: { min: 900, max: 2100 }, days: 3, most: 60000, perDay: 20000, problems: [], why: null };
  assert.equal(peopleText(r), '900 to 2,100'); assert.equal(peopleText({ ...r, people: null }), null); assert.match(noReach('few'), /1,000/); assert.match(noReach('data'), /enough data/);
  const b = reachBody(20000, 3, {}, ['feed'], null, 1)!; assert.equal(b.endAt - b.startAt, 3 * 86_400_000); assert.equal(b.startAt, 3_600_000); assert.equal(reachBody(NaN, 3, {}), null); assert.equal(reachBody(20000, 0, {}), null);
});
test('a better version is named only when the server says so', () => {
  const v = (key: 'A' | 'B', views: number | null, taps: number | null) => ({ id: key, key, title: key, live: true, views, taps });
  const t: Test = { status: 'running', day: 3, days: 5, until: 1, need: 1000, enough: false, ahead: null, use: null, versions: [v('A', null, null), v('B', null, null)] };
  assert.match(testText(t), /1,000/); assert.equal(tapsText(t.versions[0]), null); const e = { ...t, enough: true, versions: [v('A', 1000, 64), v('B', 1000, 91)] };
  assert.match(testText(e), /Too close/); assert.equal(testText({ ...e, ahead: 'B' }), 'B is ahead.'); assert.equal(tapsText(e.versions[1]), '91 taps from 1,000 views'); assert.equal(testText({ ...e, status: 'chosen', use: 'B' }), 'Only version B is shown now.');
});
