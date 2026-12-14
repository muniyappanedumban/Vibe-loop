import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COLOURS, FONTS, FRAMES, LAYOUTS, frameRadius, coverColours, dropHeight, dropWidth, nameFont } from '../src/lib/profileTheme.ts';

test('no theme, or an unknown one: the profile as it was', () => {
  for (const t of [null, undefined, { colour: '', font: '', layout: '' }, { colour: 'x', font: 'x', layout: 'x' }]) { assert.equal(coverColours(t), null); assert.equal(nameFont(t, 'ios'), null); assert.equal(dropWidth(t, 4, '49%'), '49%'); }
});
test('layouts', () => {
  const w = (layout: string) => [0, 1, 2, 3].map(i => dropWidth({ colour: '', font: '', layout }, i, '32%'));
  assert.deepEqual(w('list'), Array(4).fill('100%')); assert.deepEqual(w('mosaic'), ['100%', '48.5%', '48.5%', '100%']); assert.deepEqual([0, 1].map(i => dropHeight({ colour: '', font: '', layout: 'mosaic' }, i, 150)), [320, 150]); assert.equal(dropHeight(null, 0, 150), 150); assert.equal(nameFont({ colour: '', font: 'serif', layout: '' }, 'ios')?.fontFamily, 'Georgia');
});
test('the choices are the server\'s; white text stays readable on every colour', () => {
  const py = readFileSync(new URL('../../backend/app/profile_theme.py', import.meta.url), 'utf8');
  const of = (k: string) => [...py.match(new RegExp(`${k}: Literal\\[([^\\]]*)\\]`))![1].matchAll(/"([a-z]+)"/g)].map(m => m[1]);
  assert.deepEqual([of('colour'), of('font'), of('layout'), of('frame')], [Object.keys(COLOURS), FONTS, LAYOUTS, FRAMES]);
  const lum = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)).reduce((a, c, i) => a + c * [0.2126, 0.7152, 0.0722][i], 0);
  for (const c of Object.values(COLOURS).flat()) assert.ok(1.05 / (lum(c) + 0.05) >= 4.5, c);
});

test('M14 photo frame: a fixed shape, none = the design decides', () => {
  const r = (frame?: string) => frameRadius(frame === undefined ? null : { colour: '', font: '', layout: '', frame }, 100);
  assert.deepEqual([r(), r(''), r('x'), r('circle'), r('soft'), r('square')], [null, null, null, 50, 30, 12]);
});
