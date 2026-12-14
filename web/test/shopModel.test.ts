import { test } from 'node:test';
import assert from 'node:assert/strict';
import { easyBody, heldFor, holdMode, pinsOf, shows, type Easy, type Options } from '../src/shopModel.ts';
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
