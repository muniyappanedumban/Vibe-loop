import test from 'node:test'; import assert from 'node:assert/strict';
import { costOf, decodeLine, fitWay, linePoints, metres, minutes, num, priceOld, reachAt, tollFree } from '../src/lib/tripRoute.ts';
import { homeTarget, pinAt } from '../src/lib/cityMap.ts';
const enc = (p: number[][]) => { let o = '', a = 0, b = 0; const e = (n: number) => { let v = n < 0 ? ~(n << 1) : n << 1, s = ''; while (v >= 32) { s += String.fromCharCode((32 | (v & 31)) + 63); v >>= 5; } return s + String.fromCharCode(v + 63); }; for (const [x, y] of p) { const i = Math.round(x * 1e6), j = Math.round(y * 1e6); o += e(i - a) + e(j - b); a = i; b = j; } return o; };
test('the line is read back, in any part of India, and a cut one does not break the map', () => {
  for (const w of [[[11.4102, 76.695], [11.3494, 76.7939]], [[34.1526, 77.5771], [8.0883, 77.5385], [27.4728, 94.912]]]) {
    const s = enc(w), d = decodeLine(s); assert.equal(d.length, w.length); d.forEach((p, i) => { assert.ok(Math.abs(p.lat - w[i][0]) < 2e-6 && Math.abs(p.lng - w[i][1]) < 2e-6); });
    assert.ok(decodeLine(s.slice(0, -2)).length < w.length); }
  assert.deepEqual(decodeLine(''), []);
});
test('the whole way fits the view, from one street to the length of India', () => {
  for (const pts of [[{ lat: 11.41, lng: 76.695 }, { lat: 11.411, lng: 76.696 }], [{ lat: 34.15, lng: 77.57 }, { lat: 8.08, lng: 77.53 }]]) {
    const f = fitWay(pts, 360, 420)!; for (const p of pts) { const q = pinAt(p, f.mid, f.z, 360, 420); assert.ok(q.left >= 0 && q.left <= 360 && q.top >= 0 && q.top <= 420, JSON.stringify(q)); } }
  assert.equal(fitWay([], 360, 420), null);
  const many = Array.from({ length: 5000 }, (_, i) => ({ lat: 11 + i * 1e-5, lng: 76 })); assert.ok(linePoints(many, many[0], 10, 360, 420).split(' ').length < 100);
});
test('the cost sum', () => {
  const b = { km: 100, per: 20, price: 100, toll: 50, people: 4, left: null, back: false };
  assert.deepEqual(costOf(b), { km: 100, need: 5, fuel: 500, toll: 50, total: 550, each: 137.5, range: null, enough: null });
  const r = costOf({ ...b, back: true, left: 6 })!; assert.equal(r.total, 1100); assert.equal(r.range, 120); assert.equal(r.enough, false);
  assert.equal(costOf({ ...b, left: 5 })!.enough, true); assert.equal(costOf({ ...b, people: 0 })!.each, 550);
  for (const x of [{ km: NaN }, { per: 0 }, { price: NaN }, { km: -3 }]) assert.equal(costOf({ ...b, ...x }), null);      // never a half sum
  assert.ok(tollFree('two') && tollFree('auto') && !tollFree('car') && !tollFree('bus')); assert.ok(Number.isNaN(num(''))); assert.equal(num('12,5'), 12.5);
});
test('words people read', () => {
  assert.equal(metres(40), '40 m'); assert.equal(metres(1500), '1.5 km'); assert.equal(minutes(45), '45 min'); assert.equal(minutes(125), '2 h 5 min'); assert.equal(minutes(120), '2 h');
  assert.match(reachAt(30, new Date('2026-12-14T10:00:00Z')), /4:00/); assert.equal(priceOld(0, 31 * 864e5), true); assert.equal(priceOld(undefined, 1), false);
  assert.deepEqual(homeTarget('cost', 'hush'), { route: 'TripCost', params: { side: 'hush' } });
});
