// Enterprise branch map (off): filter, groups, status marks without green, radius limits.
import test from 'node:test';
import assert from 'node:assert/strict';
import { choices, filtered, grouped, placed, radiusKm, STATUS, statusOf, viewOfAll } from '../src/entBranchMap.ts';
import { INDIA } from '../src/mapMath.ts';

const B = [
  { id: 'b1', name: 'Anna Nagar', brand: 'Tea Co', zone: 'South', lat: 13.085, lng: 80.21, radiusM: 3000, status: 'open' },
  { id: 'b2', name: 'T Nagar', brand: 'Tea Co', zone: 'South', lat: 13.04, lng: 80.234, radiusM: 10, status: 'open' },
  { id: 'b3', name: 'Andheri', brand: 'Snack Co', zone: 'West', lat: 19.119, lng: 72.847, status: 'closed' },
  { id: 'b4', name: 'No place yet', brand: 'Snack Co', zone: 'West', lat: null, lng: null, status: 'weird' },
];
test('filter by brand, zone and status; the choices come from the branches', () => {
  assert.deepEqual(choices(B), { brands: ['Snack Co', 'Tea Co'], zones: ['South', 'West'] });
  assert.deepEqual(filtered(B, { brand: 'Tea Co', status: 'open' }).map(b => b.id), ['b1', 'b2']);
  assert.equal(filtered(B, {}).length, 4);
});
test('zoomed out, near branches are one group; zoomed in, they are apart; a branch with no position is never pinned', () => {
  const far = grouped(B, INDIA); assert.equal(far.length, 2); assert.deepEqual(far.map(p => p.items.length).sort(), [1, 2]);
  const near = grouped(B, { lat: 13.06, lng: 80.22, span: 0.2 }); assert.deepEqual(near.map(p => p.items.length), [1, 1]);
  assert.ok(!placed(B[3]) && grouped(B, INDIA).every(p => p.items.every(b => b.id !== 'b4')));
  assert.deepEqual(grouped(B, INDIA), grouped([...B].reverse(), INDIA));
});
test('a status is a colour, a shape and a word; none is green; an unknown one is still shown', () => {
  const shapes = Object.entries(STATUS).filter(([k]) => k !== 'other').map(([, s]) => s.shape); assert.equal(new Set(shapes).size, shapes.length);
  for (const s of Object.values(STATUS)) { const [r, g, b] = [1, 3, 5].map(i => parseInt(s.color.slice(i, i + 2), 16)); assert.ok(!(g > r && g > b), s.color); }
  assert.equal(statusOf(B[3]).label, 'Other');
});
test('the radius is drawn only at a sensible size; the view holds every placed branch', () => {
  assert.equal(radiusKm(B[0]), 3); assert.equal(radiusKm(B[1]), null); assert.equal(radiusKm(B[2]), null);
  const v = viewOfAll(B, INDIA); assert.ok(v.lat > 13 && v.lat < 19.2 && v.span > 6 && v.span <= 33);
  assert.deepEqual(viewOfAll([B[3]], INDIA), INDIA);
});
