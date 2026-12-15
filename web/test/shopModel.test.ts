import { test } from 'node:test';
import assert from 'node:assert/strict';
import { anyone, easyBody, fromRaji, peopleOf, peopleOut, peopleText, placeText, heldFor, holdMode, noTimes, pinsOf, shows, span, timesOf, timesOut, timesText, type Easy, type Options } from '../src/shopModel.ts';
import { mayOpen } from '../src/roleMenu.ts';
const o = { on: { easy: true }, minBudget: 50000, maxPins: 100 } as unknown as Options;
const d: Easy = { line: 'Fresh dosa daily', photo: null, how: 'circle', circle: { lat: 13, lng: 80, km: 3, label: '' }, pins: '', budget: '₹1,000', days: '7' };
const no = (x: Partial<Easy>) => (easyBody({ ...d, ...x }, o) as { problem: string }).problem;
test('the easy form: one body, or the first missing thing', () => {
  assert.deepEqual(easyBody(d, o), { body: { line: 'Fresh dosa daily', place: { lat: 13, lng: 80, km: 3, label: '' }, budget: 100000, days: 7 } });
  assert.deepEqual((easyBody({ ...d, how: 'pins', pins: '600001, 600002 600001', photo: '/media/a.png' }, o) as { body: object }).body, { line: 'Fresh dosa daily', photo: '/media/a.png', place: { pins: ['600001', '600002'] }, budget: 100000, days: 7 });
  assert.equal((easyBody({ ...d, url: ' https://dosa.example ' }, o) as { body: { url: string } }).body.url, 'https://dosa.example'); assert.match(no({ url: 'http://x.in' }), /https/);
  assert.match(no({ line: 'a' }), /one line/); assert.match(no({ line: 'Dosa' }), /10 letters/); assert.match(no({ circle: null }), /map/); assert.match(no({ how: 'pins' }), /PIN/); assert.match(no({ how: 'pins', pins: '123' }), /6 digits/);
  assert.match(no({ budget: '499' }), /₹500/); assert.match(no({ budget: 'x' }), /₹500/); assert.match(no({ days: '91' }), /90/); assert.match(no({ days: '1.5' }), /90/);
});
test('a company names its brand', () => { assert.deepEqual(easyBody(d, o, true), { problem: 'Choose the brand this ad is for' }); assert.equal((easyBody({ ...d, brandId: 'b1' }, o, true) as { body: { brandId: string } }).body.brandId, 'b1'); });
test('the hold card: its buttons come from the state, a stop by LoopVib has none', () => {
  const k = (key: string) => holdMode({ key, label: '' });
  assert.deepEqual(['running', 'waiting', 'held', 'held_until', 'stopped', 'review', 'draft', 'ended'].map(k), ['hold', 'hold', 'run', 'run', 'stopped', null, null, null]); assert.equal(holdMode(undefined), null);
  assert.equal(heldFor(51 * 3600_000), '2 days 3 hours'); assert.equal(heldFor(3600_000), '1 hour'); assert.equal(heldFor(undefined), 'less than an hour');
});
test('nothing shows unless the server says it is on', () => {
  assert.equal(shows(null, 'easy'), false); assert.equal(shows(o, 'hold'), false); assert.equal(shows(o, 'easy'), true); assert.deepEqual(pinsOf(' 1,2;1 '), ['1', '2']);
  assert.equal(mayOpen(['campaigns.read'], '/easy'), false); assert.equal(mayOpen(['campaigns.write'], '/easy'), true);
});
test('times: what is sent, what is read back, and how it reads', () => {
  assert.equal(timesOut(noTimes), undefined); assert.equal(timesOut({ ids: [], own: [{ from: '17:00', to: '' }], days: [] }), undefined);
  assert.deepEqual(timesOut({ ids: ['evening'], own: [{ from: '22:00', to: '02:00' }], days: ['mon'] }), { ids: ['evening'], own: [{ from: '22:00', to: '02:00' }], days: ['mon'] });
  const kept = { ids: ['evening'], list: [{ id: 'evening', name: 'Evening', from: '17:00', to: '21:00' }], own: [{ from: '22:30', to: '02:00' }], days: ['mon', 'tue'] };
  assert.deepEqual(timesOf(kept), { ids: ['evening'], own: kept.own, days: ['mon', 'tue'] }); assert.equal(timesText(kept), 'Evening (5 pm – 9 pm), 10:30 pm – 2 am (next day) · Mon, Tue');
  assert.equal(timesText(undefined), null); assert.equal(timesText({ list: [], own: [{ from: '00:00', to: '23:59' }], days: ['sun'] }), 'all day · Sun'); assert.equal(span({ from: '12:00', to: '13:30' }), '12 pm – 1:30 pm');
  assert.deepEqual((easyBody({ ...d, slots: ['evening'] }, o) as { body: { slots: string[] } }).body.slots, ['evening']);
});
test('who it is for: sent only when chosen; jobs, property and loans never carry age or gender', () => {
  assert.deepEqual(peopleOut(anyone), {}); const p = { ...anyone, min: 25, max: 40, gender: 'women' as const, devices: ['mobile'] };
  assert.deepEqual(peopleOut(p), { age: { min: 25, max: 40 }, gender: 'women', devices: ['mobile'] }); assert.deepEqual(peopleOut({ ...p, category: 'loans' }), { category: 'loans', devices: ['mobile'] });
  assert.deepEqual(peopleOf(peopleOut(p)), p); assert.equal(peopleText(peopleOut(p)), 'Age 25 to 40 · Women · Phone'); assert.equal(peopleText({ age: { min: 50, max: 65 } }), 'Age 50 and over'); assert.equal(peopleText({}), null);
});
test('RAJI fills only what it understood', () => {
  const d = { line: 'Old', photo: null, how: 'pins' as const, circle: null, pins: '600001', budget: '500', days: '7' };
  assert.deepEqual(fromRaji(d, { budget: 80000, slots: ['evening'] }), { ...d, budget: '800', slots: ['evening'] });
});
test('the place of an ad is said in words', () => {
  assert.equal(placeText({ countries: ['IN'] }), '');
  assert.equal(placeText({ radius: { lat: 13, lng: 80, km: 3, label: 'T Nagar' } }), 'Within 3 km of T Nagar');
  assert.equal(placeText({ radius: { lat: 13, lng: 80, km: 9, minKm: 2 } }), '2 to 9 km of the place you chose');
  assert.equal(placeText({ zone: { pins: ['1', '2', '3', '4', '5', '6', '7'], excludeStates: ['KA'] } }), 'PIN codes 1, 2, 3, 4, 5 and 2 more · Not states KA');
});
