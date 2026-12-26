import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fromRaji, areaProblem, anyWho, clock, NO_WHO, whoBody, whoProblem, clockText, easyBody, easyProblem, firstKm, heldDays, holdDays, kmChoices, mayHold, mayRunAgain, pins, whenText, type AdOptions, type Easy } from '../src/lib/shopAd.ts';

const ist = (s: string) => Date.parse(s + '+05:30');
const o: AdOptions = { on: { easy: true, slots: true }, slots: [{ id: 'morning', name: 'Morning', from: '06:00', to: '11:00', cpm: null }, { id: 'evening', name: 'Evening', from: '16:00', to: '22:00', cpm: null }], minBudget: 50000, cpm: 15000, radius: { enabled: true, minKm: 1, maxKm: 10 }, minSlotMinutes: 30, maxZones: 5, maxPins: 3, holdsPerDay: 5, minPeople: 1000, noAgeGender: [] };
const e: Easy = { line: 'Hot tea', url: '', brandId: null, needsBrand: false, hasPhoto: true, at: { lat: 12.12, lng: 78.16, label: 'Dharmapuri' }, km: 3, byPins: false, pins: '', budget: '500', days: '5', slots: [] };

test('times are India time, in words a shop says', () => {
  const now = ist('2026-12-14T13:00:00');      // a Monday
  assert.equal(whenText(ist('2026-12-14T16:00:00'), now), '4 pm'); assert.equal(whenText(ist('2026-12-15T00:00:00'), now), 'tomorrow 12 am');
  assert.equal(whenText(ist('2026-12-18T06:30:00'), now), 'Friday 6.30 am'); assert.equal(whenText(ist('2026-12-25T16:00:00'), now), '25 Dec 4 pm');
  assert.equal(whenText(ist('2026-12-15T00:10:00'), ist('2026-12-14T23:50:00')), 'tomorrow 12.10 am');
  assert.deepEqual(['00:00', '24:00', '12:00', '17:30'].map(clockText), ['12 am', '12 am', '12 pm', '5.30 pm']);
});
test('a hold may end from tomorrow, never on or after the ad’s last moment', () => {
  const now = ist('2026-12-14T13:00:00'), l = holdDays(ist('2026-12-17T00:00:00'), now);
  assert.deepEqual(l.map(x => x.label), ['Tomorrow', 'Wednesday']); assert.equal(l[0].at, ist('2026-12-15T00:00:00')); assert.equal(holdDays(now + 1000, now).length, 0);
});
test('what the shop may press: nothing on an ad LoopVib stopped', () => {
  for (const k of ['running', 'waiting'] as const) assert.ok(mayHold({ key: k, label: '' }) && !mayRunAgain({ key: k, label: '' }));
  for (const k of ['held', 'held_until'] as const) assert.ok(!mayHold({ key: k, label: '' }) && mayRunAgain({ key: k, label: '' }));
  for (const k of ['stopped', 'review', 'changes', 'draft', 'ended'] as const) assert.ok(!mayHold({ key: k, label: '' }) && !mayRunAgain({ key: k, label: '' }));
  assert.equal(heldDays({ key: 'held', label: '', heldMs: 2 * 86_400_000 + 5 }), 2);
});
test('PIN codes: commas or spaces, no doubles, the wrong one said back', () => {
  assert.deepEqual(pins('636701, 636705 636701', 3), { list: ['636701', '636705'], problem: null });
  assert.match(pins('63670', 3).problem!, /63670/); assert.match(pins('036701', 3).problem!, /036701/); assert.match(pins('636701 636702 636703 636704', 3).problem!, /Up to 3/);
});
test('each step says what is missing; the body is the contract’s', () => {
  assert.ok(easyProblem(0, { ...e, line: ' a ' }, o)); assert.ok(easyProblem(1, { ...e, at: null }, o)); assert.ok(easyProblem(1, { ...e, byPins: true }, o));
  assert.match(easyProblem(2, { ...e, budget: '499' }, o)!, /₹500/); for (const days of ['', '0', '91']) assert.ok(easyProblem(2, { ...e, days }, o)); for (const s of [0, 1, 2]) assert.equal(easyProblem(s, e, o), null);
  assert.deepEqual(easyBody(e, o), { line: 'Hot tea', place: { lat: 12.12, lng: 78.16, km: 3, label: 'Dharmapuri' }, budget: 50000, days: 5 });
  assert.deepEqual(easyBody({ ...e, byPins: true, pins: '636701', slots: ['evening'] }, o, '/media/a.jpg'), { line: 'Hot tea', photo: '/media/a.jpg', place: { pins: ['636701'] }, budget: 50000, days: 5, slots: ['evening'] });
  assert.equal('slots' in easyBody({ ...e, slots: ['morning', 'evening'] }, o), false); assert.equal('slots' in easyBody({ ...e, slots: ['evening'] }, { ...o, on: { easy: true } }), false);
  assert.match(easyProblem(0, { ...e, hasPhoto: false }, o)!, /10 letters/); assert.match(easyProblem(0, { ...e, url: 'http://a.in' }, o)!, /https/); assert.match(easyProblem(0, { ...e, needsBrand: true }, o)!, /brand/);
  const full = easyBody({ ...e, url: ' https://a.in ', needsBrand: true, brandId: 'b1' }, o); assert.equal(full.url, 'https://a.in'); assert.equal(full.brandId, 'b1');
  const free = { days: 3, giftId: '' }; assert.match(easyProblem(2, { ...e, budget: '' }, o, free)!, /1 to 3 days/); assert.equal(easyProblem(2, { ...e, budget: '', days: '3' }, o, free), null); assert.equal(easyProblem(2, { ...e, days: '2' }, o, { days: 1, giftId: 'g1' }), 'This ad runs for 1 day.');
  const fb = easyBody({ ...e, days: '3' }, o, undefined, free); assert.equal(fb.free, true); assert.ok(!('budget' in fb) && !('giftId' in fb)); assert.equal(easyBody(e, o, undefined, { days: 5, giftId: 'g1' }).giftId, 'g1'); assert.ok(!('free' in easyBody(e, o)));      // no budget goes with a free ad or a gift
  assert.deepEqual(kmChoices(o.radius), [1, 3, 5, 10]); assert.equal(firstKm({ minKm: 5, maxKm: 50 }), 5); assert.equal(firstKm({ minKm: 1, maxKm: 2 }), 2);
});
test('hold and run again take the place of pause and resume, never stand beside them', () => {
  const b = readFileSync('src/screens/Business.tsx', 'utf8'), d = readFileSync('src/ads/readScreens.tsx', 'utf8');
  assert.match(b, /!run && \['approved', 'active'\]/); assert.match(b, /!run && c\.status === 'paused'/); assert.match(d, /!hold \|\| \(a !== 'pause' && a !== 'resume'\)/);
});
test('the question about woman or man: once, never in Hush, closing it is an answer; the device kind goes only while that part is on', () => {
  const a = readFileSync('src/components/AdsAbout.tsx', 'utf8'), s = readFileSync('src/components/Sponsored.tsx', 'utf8'), p = readFileSync('src/screens/AdPreferences.tsx', 'utf8');
  assert.match(a, /onRequestClose=\{\(\) => say\('unsaid'\)\}/); assert.match(a, /side !== 'social'\) return null/); assert.match(a, /!r\?\.ask/); assert.match(a, /askedToday\(\)/);
  assert.match(s, /adsDevice === true \? `&form=/); assert.match(p, /<AdsAboutCard/); assert.match(p, /<LocationChoiceCard/);
});
test('more choices: only what is on is sent, jobs, property and loans never go by age or gender, and wrong ages or hours are said', () => {
  const all = { ...o, minSlotMinutes: 30, noAgeGender: ['jobs', 'property', 'loans'], on: { age: true, gender: true, device: true, readLang: true, slots: true } };
  const w = { ...NO_WHO, kind: 'food', ages: '25 to 34', gender: 'women' as const, devices: ['mobile'], langs: ['ta'], slots: ['evening'], days: ['sun', 'mon'], ownFrom: '17', ownTo: '20.30' };
  assert.deepEqual(whoBody(w, all), { category: 'food', age: { min: 25, max: 34 }, gender: 'women', devices: ['mobile'], langs: ['ta'], slots: { ids: ['evening'], own: [{ from: '17:00', to: '20:30' }], days: ['mon', 'sun'] } });
  assert.deepEqual(whoBody(w, { ...all, on: {} }), {}); assert.deepEqual(whoBody(NO_WHO, all), {}); assert.equal(anyWho({ ...all, on: { easy: true, hold: true } }), false); assert.equal(anyWho(null), false);
  const job = whoBody({ ...w, kind: 'jobs' }, all); assert.equal(job.category, 'jobs'); assert.ok(!('age' in job) && !('gender' in job)); assert.equal(whoProblem({ ...w, kind: 'jobs', ages: 'own', from: '9', to: '4' }, all), null);
  assert.equal(whoProblem(w, all), null); for (const [from, to] of [['17', '30'], ['40', '30'], ['20', '70'], ['', '']]) assert.ok(whoProblem({ ...w, ages: 'own', from, to }, all));
  assert.ok(whoProblem({ ...w, ownTo: '' }, all)); assert.ok(whoProblem({ ...w, ownFrom: '17:00', ownTo: '17:10' }, all)); assert.equal(whoProblem({ ...w, ownFrom: '22:00', ownTo: '02:00' }, all), null);
  assert.match(whoProblem({ ...w, kind: '' }, all)!, /about/); assert.equal(whoProblem({ ...w, kind: '' }, { ...all, on: {} }), null); assert.match(whoProblem(w, all, true)!, /chat or a form/); assert.equal(whoProblem({ ...w, gender: '' }, all, true), null);
  assert.deepEqual(fromRaji(e, { line: 'Tea shop', budget: 80000, days: 10 }), { ...e, line: 'Tea shop', budget: '800', days: '10' }); assert.deepEqual(fromRaji(e, {}), e);
  assert.equal(clock('24:00'), null); assert.equal(clock('9:05'), '09:05');
});
test('a drawn area keeps the server\u2019s limits, and goes only while that part is on', () => {
  const sq: [number, number][] = [[12.1, 78.1], [12.1, 78.15], [12.15, 78.15], [12.15, 78.1]];
  assert.equal(areaProblem(sq, 1), null); assert.match(areaProblem(sq.slice(0, 2), 1)!, /3 corners/); assert.match(areaProblem(sq, 10)!, /10 km/); assert.match(areaProblem([[1, 78], [2, 79], [3, 78]], 1)!, /India/);
  assert.ok(areaProblem([[12.1, 78.1], [12.2, 78.2], [12.1001, 78.1001]], 1)); assert.ok(areaProblem(Array.from({ length: 51 }, () => sq[0]), 1));
  const w = { ...NO_WHO, areas: [{ name: 'Area 1', points: sq }] }; assert.deepEqual(whoBody(w, { ...o, on: { smallZones: true } }), { areas: w.areas }); assert.deepEqual(whoBody(w, o), {});
});
test('what an ad may be about follows the admin: a closed kind is refused, and every ad says it when the admin wants that', () => {
  const quiet = { ...o, on: {} }, on: AdOptions = { ...quiet, about: { closed: ['travel'], ask: true } };
  assert.equal(anyWho(quiet), false); assert.equal(anyWho(on), true);      // the question has a place to stand, also with every other part off
  assert.match(whoProblem(NO_WHO, on)!, /Say what this ad is about/); assert.match(whoProblem({ ...NO_WHO, kind: 'travel' }, on)!, /at the moment/);
  assert.equal(whoProblem({ ...NO_WHO, kind: 'food' }, on), null); assert.deepEqual(whoBody({ ...NO_WHO, kind: 'food' }, on), { category: 'food' });
  assert.equal(whoProblem(NO_WHO, quiet), null);      // a server that doesn't say anything about it asks nothing
});
