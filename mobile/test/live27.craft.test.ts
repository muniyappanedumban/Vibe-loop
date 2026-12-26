import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { doorOf, nightList, pieceOf, racers, roomThings, shorter, wallOf, WALL } from '../src/lib/live27/craftReal';
const way = (by: string, km: number, m: number, low?: number) => ({ by, km, minutes: [m, m] as [number, number], fare: low === undefined ? null : { low, high: low + 50 } });
test('the ways race by their own numbers; a cheapest needs two known fares; one way is no race', () => {
  const r = racers([way('car', 140, 160), way('train', 138, 200, 90), way('bus', 150, 220, 120)]); assert.deepEqual(r.map(x => [x.tag, x.way.by]), [['fast', 'car'], ['cheap', 'train']]);   // the train is the shortest too: it stands once
  assert.equal(r[0].part, 1); assert.equal(r[1].part, 0.8); assert.deepEqual(racers([way('car', 140, 160), way('bike', 130, 190, 5)]).map(x => x.tag), ['fast', 'short']); assert.deepEqual(racers([way('car', 1, 10)]), []);
});
test('a circle maps back to the piece of the whole photo that was shown', () => {
  assert.deepEqual(pieceOf('0,0,360,480', 300, 400), { sx: 0, sy: 0, sw: 1, sh: 1 }); const w = pieceOf('0,0,360,480', 600, 400)!; assert.equal(w.sx, 0.25); assert.equal(w.sw, 0.5);   // a wide photo: the middle
  const t = pieceOf('90,120,180,240', 300, 800)!; assert.ok(Math.abs(t.sy - (0.35 * 400 + 100) / 800) < 1e-9 && Math.abs(t.sh - 0.125) < 1e-9);
  for (const bad of ['1,2,3', 'a,b,c,d', '10,10,12,12', 5, null]) assert.equal(pieceOf(bad, 300, 400), null); assert.equal(pieceOf('0,0,99,99', 0, 0), null);
});
test('only things with a real kind of help stand in the room', () => {
  assert.deepEqual(roomThings([{ id: 'cleaning', name: 'Cleaning' }, { id: 'garden', name: 'Garden care' }]).map(x => [x.id, x.kind]), [['sofa', 'cleaning'], ['plant', 'garden'], ['floor', 'cleaning']]);
  assert.deepEqual(roomThings([{ id: 'x1', name: 'AC service' }]).map(x => x.id), ['ac']); assert.deepEqual(roomThings([{ id: 'cityguide', name: 'City guide' }]), []);
});
test('at the door is the helper\'s own word, never the clock', () => {
  const v = { state: 'yes', step: 'way', store: { name: 'Asha' }, times: { way: 1 }, about: 20, delay: null }, min = 60_000;
  assert.deepEqual(doorOf(v, 10 * min + 1), { name: 'Asha', state: 'way', part: 0.5, mins: 10 }); assert.deepEqual(doorOf(v, 90 * min + 1), { name: 'Asha', state: 'way', part: 0.95, mins: 0 }); assert.equal(doorOf({ ...v, delay: { minutes: 20 } }, 10 * min)!.mins, 30);
  assert.equal(doorOf({ ...v, about: null }, 5)!.part, null); assert.equal(doorOf({ ...v, step: 'here' }, 5)!.state, 'here'); assert.equal(doorOf({ ...v, step: null }, 5), null); assert.equal(doorOf({ ...v, state: 'cancelled' }, 5), null);
});
test('the wall takes one photo for each post, nothing locked, paid for or a video', () => {
  const p = (id: string, more: object = {}) => ({ id, mediaUrl: `/${id}.jpg`, mediaKind: 'image', text: ' a  b ', ...more });
  assert.deepEqual(wallOf([p('1'), p('1'), p('2', { mediaKind: 'video' }), p('3', { sponsored: true }), p('4', { earlyAccess: { locked: true } }), p('5', { kind: 'thought' }), p('6', { media: [{ url: '/x.jpg', kind: 'image' }, { url: '/y.jpg', kind: 'image' }] })], u => 'h' + u).map(x => [x.id, x.url, x.say]), [['1', 'h/1.jpg', 'a b'], ['6', 'h/x.jpg', 'a b']]);
  assert.equal(wallOf(Array.from({ length: 60 }, (_, i) => p('n' + i)), u => u).length, WALL);
});
test('small ones: the evening, the energy line, the yes that has one way out', () => {
  assert.deepEqual(nightList('1,5,9,x,2'), [1, 5, 2]); assert.deepEqual(nightList(3), []); assert.equal(shorter(Array.from({ length: 3600 }, (_, i) => (i === 1234 ? 1 : 0))).filter(x => x === 1).length, 1); assert.equal(shorter([1, 2]).length, 2);
  const src = readFileSync(new URL('../src/components/engines/live27/craft.tsx', import.meta.url), 'utf8'); assert.equal(src.split('/send`').length, 2); assert.ok(src.includes('yesBody(it)') && !src.includes('/pay'));
  const page = readFileSync(new URL('../../backend/app/assets/live/g_craft.js', import.meta.url), 'utf8'); for (const n of ['Amma', 'Arjun', 'Kabir', '₹']) assert.ok(!page.includes(n), n);   // no sample people or prices in the page
});
