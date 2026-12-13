// R190 conform (13 Dec): a text that names no font gets Skyline's; one that names its own is left alone; nothing else is touched.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { skyFaceFor, withSkyFont } from '../src/theme/skylineFace.ts';

const Text = () => null, View = () => null;
const flat = (s: any): any => (Array.isArray(s) ? Object.assign({}, ...s.map(flat)) : s || {});
const make = (type: unknown, props: any, key?: string) => ({ type, props, key });
const wrapped = (os: string, bold = true) => withSkyFont(make, t => t === Text, flat, os, () => bold);

test('the face follows the weight', () => {
  assert.deepEqual(skyFaceFor('800', 'ios', true), { fontFamily: 'Manrope', fontWeight: 'normal' });
  assert.deepEqual(skyFaceFor('700', 'android', true), { fontFamily: 'PlusJakartaSans-Bold', fontWeight: 'normal' });
  assert.deepEqual(skyFaceFor('700', 'android', false), { fontFamily: 'PlusJakartaSans' });       // no bold file: the phone thickens the text face
  assert.deepEqual(skyFaceFor(undefined, 'ios', true), { fontFamily: 'PlusJakartaSans' });
  assert.deepEqual(skyFaceFor('bold', 'web'), { fontFamily: "'Plus Jakarta Sans', sans-serif" }); // the web keeps its real weights
  assert.match(skyFaceFor(800, 'web').fontFamily, /Manrope/);
});
test('a text with no font gets one, after its own style, and keeps key and other props', () => {
  const e = wrapped('ios')(Text, { style: { fontSize: 15, fontWeight: '700' }, numberOfLines: 1 }, 'k');
  assert.equal(e.key, 'k'); assert.equal(e.props.numberOfLines, 1);
  assert.deepEqual(flat(e.props.style), { fontSize: 15, fontWeight: 'normal', fontFamily: 'PlusJakartaSans-Bold' });
});
test('a text that names its font, and anything that is not text, pass through untouched', () => {
  const own = { style: [{ fontFamily: 'Manrope' }, { fontWeight: '800' }] }, box = { style: { flex: 1 } };
  assert.equal(wrapped('ios')(Text, own).props, own); assert.equal(wrapped('ios')(View, box).props, box); assert.equal(wrapped('ios')(Text, null).props, null);
});
test('it starts only with Skyline, after the files are loaded', () => {
  const s = readFileSync(new URL('../index.ts', import.meta.url), 'utf8');
  assert.match(s, /if \(on\) \{ await loadSkyFonts\(\); skyFontEverywhere\(\); \}/);
});
test('a text inside a text keeps its parent face unless it sets its own weight', () => {
  const w = wrapped('ios'); const plain = { style: { color: 'red' }, children: 'Riya' }, strong = { style: { fontWeight: '800' }, children: '!' };
  const a = w(Text, plain), b = w(Text, strong);
  const outer = w(Text, { style: { fontWeight: '700' }, children: ['Hi ', a, b] });
  assert.equal(outer.props.children[1].props, plain);                                       // as written: inherits the bold face
  assert.equal(flat(outer.props.children[2].props.style).fontFamily, 'Manrope');            // its own weight, its own face
  assert.equal(flat(outer.props.style).fontFamily, 'PlusJakartaSans-Bold');
  assert.equal(flat(w(Text, plain).props.style).fontFamily, 'PlusJakartaSans');             // the same text on its own still gets the font
});
