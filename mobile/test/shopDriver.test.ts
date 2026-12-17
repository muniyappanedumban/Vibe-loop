import test from 'node:test';
import assert from 'node:assert/strict';
import { PAPER, clock, far, goalPart, hourWord, spoken, helpText, homeNow, hours, missingLine, nextOffer, offerLine, rupees, wishLines } from '../src/shop/driver';
import { DOCS, docBody, docProblem, lastDay } from '../src/lib/trust';

test('nobody at home: ring, wait, then back', () => {
  const t = 1_000_000;
  assert.deepEqual(homeNow(null, 0, t, 2), { rings: 0, wait: null, canRing: true, again: 0, canNeighbour: true, neighbour: null, canBack: false });
  const h = homeNow({ rings: 2, rangAt: t - 10_000, waitUntil: t + 60_000 }, 9000, t, 2); assert.equal(h.canBack, false); assert.equal(h.again, 20); assert.equal(h.canNeighbour, false);      // cash: not with a neighbour
  assert.equal(homeNow({ rings: 2, rangAt: t - 99_000, waitUntil: t - 1 }, 0, t, 2).canBack, true); assert.equal(homeNow({ rings: 1, waitUntil: t - 1 }, 0, t, 2).canBack, false);
});
test('words and amounts', () => {
  assert.equal(far(40), '50 m'); assert.equal(far(1400), '1.4 km'); assert.equal(far(null), null); assert.equal(hours(59), '59 min'); assert.equal(hours(120), '2 h'); assert.equal(clock(65), '1:05');
  assert.equal(rupees('1,250.50'), 125050); assert.equal(rupees('0'), null); assert.equal(rupees('12a'), null); assert.equal(missingLine(['pin', 'bank']), 'your PIN code, bank account or UPI');
  assert.deepEqual(wishLines({ noBell: true, landmark: 'Temple' }), ["Don't ring the bell", 'Look for: Temple']); assert.ok(helpText('place', '').length && helpText('accident', 'https://x/12,78').endsWith(' https://x/12,78'));
  assert.equal(offerLine({ away: 600, trip: 1400, minutes: 6 } as any), '600 m to the store, then 1.4 km to bring, about 6 min'); assert.equal(nextOffer([{ id: 'a' }, { id: 'b' }] as any, ['a'])?.id, 'b');
});
test('every driver paper has a form', () => { for (const p of Object.values(PAPER)) for (const k of p.kinds) assert.ok(DOCS[k], k); });
test('a paper that ends asks for its last day', () => {
  assert.equal(lastDay('31/02/2027'), null); assert.equal(new Date(lastDay('31/12/2027')!).toISOString(), '2027-12-31T18:29:59.999Z'); const now = Date.UTC(2026, 11, 16);
  const d = { kind: 'vehicle_insurance', number: 'OG-25-12', last4: '', fields: { name: 'R' }, files: ['x'] }; assert.match(docProblem(d, now)!, /last day/); assert.match(docProblem({ ...d, ends: '01/01/2025' }, now)!, /ended/); assert.equal(docProblem({ ...d, ends: '31/12/2027' }, now), null);
  assert.equal((docBody({ ...d, ends: '31/12/2027' }) as any).validUntil, lastDay('31/12/2027'));
  assert.equal(docProblem({ kind: 'driving_licence', number: 'TN2920200001234', last4: '', fields: { name: 'R', dob: '1995' }, files: ['x'] }, now), null);      // elsewhere the licence asks no day
  const v = { kind: 'vehicle_photos', number: '', last4: '', fields: {}, files: ['a', 'b', 'c'] }; assert.match(docProblem(v, now)!, /right side/); assert.equal(docProblem({ ...v, files: ['a', 'b', 'c', 'd'] }, now), null);
});
test('my day: the goal bar stays inside, hours are words, and nothing private is read aloud', () => {
  const m = { goal: 1000, typed: 0, earned: 1500, known: true, left: 0, busy: null, remind: [] } as any; assert.equal(goalPart(m), 1); assert.equal(goalPart({ ...m, earned: 250 }), 0.25); assert.equal(goalPart({ ...m, goal: null }), 0); assert.deepEqual([0, 12, 19, 24].map(hourWord), ['12 am', '12 pm', '7 pm', '12 am']);
  assert.equal(spoken({ from: 'Selvi Foods', area: 'Lake Road', cashPaise: 34000, to: { name: 'Anu' } } as any, { job: 'New job from {f}', to: 'To {t}', cash: 'Collect {a} rupees' }), 'New job from Selvi Foods. To Lake Road. Collect 340 rupees');
});
