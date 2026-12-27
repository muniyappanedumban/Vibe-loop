// The filter list of 26 Dec (features.trueFilters, OFF): real colour, one list, and every retired key still has a look.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { GONE, LOOK_CATS, OFF, OLD, ROWS } from '../src/lib/newLooks.data.ts';
import { LOOKS, OFFERED, startsOff, cssFilter, edges, forKind, grainOf, isNewKey, letGo, matrix, newLook, nowKey, shade, svgMatrix, swiped, tint, washesOf } from '../src/lib/newLooks.ts';
import { PHOTO, VIDEO } from '../src/lib/filterCatalog.ts';
const read = (p: string) => fs.readFileSync(new URL(p, import.meta.url), 'utf8');
const by = (id: string) => LOOKS.find(l => l.id === id)!;
test('the phone and the server hold the same list', () => {
  const j = JSON.parse(read('../../backend/app/data/new_looks.json'));
  assert.deepEqual(j.cats, [...LOOK_CATS]); assert.deepEqual(j.rows, ROWS); assert.deepEqual(j.old, OLD); assert.deepEqual([j.gone, j.off], [GONE, OFF]);
});
test('the frames are in no picker, the studio and cinema looks are, and an old post keeps its frame', () => {
  assert.ok(OFFERED.every(l => l.cat !== 'Frames' && !l.frame)); assert.equal(OFFERED.length, LOOKS.length - 11); assert.ok(startsOff('Frames') && startsOff('Bent worlds') && !startsOff('Studio'));
  for (const c of ['Studio', 'Cinema']) assert.equal(OFFERED.filter(l => l.cat === c).length, 8); assert.equal(newLook('lkgarland', true)!.frame, 'festival');
  assert.match(read('../src/components/LookPicker.tsx'), /OFFERED\.map/);
});
test('names, keys and categories are sound', () => {
  assert.equal(new Set(LOOKS.map(l => l.id)).size, LOOKS.length); assert.equal(new Set(LOOKS.map(l => l.name)).size, LOOKS.length);
  for (const l of LOOKS) { assert.match(l.id, /^(none|lk[a-z]{2,17})$/); assert.ok((LOOK_CATS as readonly string[]).includes(l.cat), l.id); for (const w of l.washes) assert.ok(['multiply', 'screen'].includes(w.blend), l.id); }
  for (const n of ['Original', 'Sunday', 'Midnight', 'Peach', 'Silver', 'Pop']) assert.ok(LOOKS.some(l => l.name === n), n);
});
test('every retired key has a new look, and its frame stays', () => {
  const lens = [...read('../src/components/Lens.tsx').matchAll(/\{ key: '([a-z]+)'/g)].map(m => m[1]).filter(k => k !== 'none');
  for (const k of [...lens, ...PHOTO.map((_, i) => `fc_p${i}`), ...VIDEO.map((_, i) => `fc_v${i}`)]) { assert.ok(OLD[k], k); assert.ok(LOOKS.some(l => l.id === nowKey(k)), k); }
  assert.equal(newLook('polaroid', true)!.frame, 'polaroid'); assert.equal(newLook('fc_p5', true)!.frame, 'cinema'); assert.equal(newLook('warm', false), null); assert.equal(newLook('warm', true)!.id, 'lkgolden');
  assert.equal(newLook('fc_p0', true), null); assert.equal(newLook('none', true), null); assert.equal(newLook('constructor', true), null); assert.ok(isNewKey('lksilver') && !isNewKey('none') && !isNewKey('noir'));
});
test('the colours are real: grey is grey, Pop is stronger, strength 0 changes nothing', () => {
  const red = [0.8, 0.2, 0.15]; const g = shade(by('lknoir'), red); assert.ok(Math.max(...g) - Math.min(...g) < 0.002);
  const p = shade(by('lkpop'), [0.6, 0.45, 0.4]); assert.ok(p[0] - p[2] > 0.3);
  for (const l of LOOKS) { for (const [i, x] of shade(l, red, 0).entries()) assert.ok(Math.abs(x - red[i]) < 0.002, l.id); assert.equal(cssFilter(l, 0), null); assert.equal(washesOf(l, 0).length, 0); assert.equal(tint(l, 0), null); }
  const half = shade(by('lksaffron'), red, 0.5), full = shade(by('lksaffron'), red); assert.ok(Math.abs(half[2] - red[2]) < Math.abs(full[2] - red[2]) + 0.001);
});
test('no look lightens a face by more than a tenth, and none loses the picture', () => {
  for (const l of LOOKS) for (const skin of [[0.95, 0.83, 0.74], [0.66, 0.42, 0.27], [0.42, 0.25, 0.16], [0.24, 0.14, 0.1]]) {
    const lum = (c: number[]) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; const a = lum(shade(l, skin)), b = lum(skin); assert.ok(a - b < 0.1 && a / b > 0.3, `${l.id} ${b.toFixed(2)} to ${a.toFixed(2)}`); }
});
test('the words for Android are the other way round; the matrix has 20 numbers', () => {
  const l = by('lkdiya'); assert.deepEqual(cssFilter(l, 1, true)!.split(' ').reverse(), cssFilter(l)!.split(' ')); assert.equal(svgMatrix(l).length, 20); assert.equal(cssFilter(by('none')), null);
  assert.deepEqual(matrix(by('none')).map(r => r.map(x => Math.round(x * 1000) / 1000)), [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]);
});
test('the plain tint keeps a middle grey right and is never opaque', () => {
  for (const l of LOOKS) { const t = tint(l); if (!t) continue; assert.ok(t.opacity <= 0.6); const want = shade(l, [0.5, 0.5, 0.5]); const c = [1, 3, 5].map(i => parseInt(t.backgroundColor.slice(i, i + 2), 16) / 255);
    if (t.opacity < 0.6) want.forEach((x, i) => assert.ok(Math.abs(0.5 * (1 - t.opacity) + c[i] * t.opacity - x) < 0.02, l.id)); }
});
test('swipe: left goes on, right goes back, round and round; a small move changes nothing', () => {
  const k = ['none', 'lksunday', 'lkpop']; assert.equal(swiped(k, 'none', 1), 'lksunday'); assert.equal(swiped(k, 'none', -1), 'lkpop'); assert.equal(swiped(k, 'lkpop', 1), 'none'); assert.equal(swiped([], 'x', 1), 'x'); assert.equal(swiped(k, 'gone', 1), 'lksunday');
  assert.equal(letGo(-90, 0, 300), 1); assert.equal(letGo(90, 0, 300), -1); assert.equal(letGo(-20, -0.6, 300), 1); assert.equal(letGo(8, 0.9, 300), 0); assert.equal(letGo(30, 0.1, 300), 0);
});
test('the admin can weaken grain and dark edges; blur stays off videos', () => {
  const l = by('lkoldfilm'); assert.ok(grainOf(l) > 0 && grainOf(l, 1, 0) === 0 && edges(l, 1, 0) === 0 && edges(l, 1, 0.5) < edges(l)); assert.ok(!forKind(by('lksoftfocus'), 'video') && forKind(by('lksoftfocus'), 'photo') && forKind(l, 'video'));
});
