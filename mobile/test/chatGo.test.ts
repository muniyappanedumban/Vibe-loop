import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { goes, liftTo } from '../src/lib/chatGo.ts';
const all = { lift: true, shop: true, visit: true, food: true, parcel: true };
test('each door needs its own part on', () => {
  assert.deepEqual(goes(all, 2, 'Anu').map(g => g.to), ['LiftFind', 'ShopBook', 'ShopNear', 'ShopParcelNew']); assert.deepEqual(goes({ ...all, shop: false }, 2, 'Anu').map(g => g.key), ['lift']);
  assert.deepEqual(goes({ ...all, lift: false, visit: false, food: false, parcel: false }, 2, 'Anu'), []); assert.equal(goes(all, 5, null).some(g => g.key === 'parcel'), false);
});
test('the number of people is taken from the chat, within what the pages take', () => { const n = (p: number) => goes({ ...all, food: false }, p, null).map(g => Object.values(g.params)[0]); assert.deepEqual(n(4), [4, 4]); assert.deepEqual(n(80), [6, 20]); assert.deepEqual(n(NaN), [1, 1]); });
test('a place or way becomes the end and start of a lift', () => {
  assert.deepEqual(liftTo({ lat: 12, lng: 78, name: ' Salem ' }), { to: { lat: 12, lng: 78, name: 'Salem' } }); assert.deepEqual(liftTo({ lat: 12, lng: 78 }, { lat: 11, lng: 77, name: 'Erode' })?.from, { lat: 11, lng: 77, name: 'Erode' });
  assert.equal(liftTo({ lat: NaN, lng: 78 }), null); assert.equal(liftTo({ lat: 0, lng: 0 }), null); assert.equal(liftTo({ lat: 12, lng: 78 }, { lat: 200, lng: 1 })?.from, undefined);
});
test('nothing is sent or booked here, and the switch stands in front', () => { const s = readFileSync('src/chat/ChatGo.tsx', 'utf8'); assert.ok(!/call\(|send\(/.test(s)); assert.equal(s.match(/useSwitch\('chatGo'\)/g)?.length, 2); });
