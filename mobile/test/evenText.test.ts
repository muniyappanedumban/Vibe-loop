// Owner 26 Dec ("alignment issues"): on Android a word sat too low in its button, tag, tab or beside its icon, because Android adds the font's
// empty top room above the first line. The browser and the iPhone don't, so no check in a browser could show it. Measured here from the font files.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { evenFor, withSkyFont } from '../src/theme/skylineFace.ts';

const dir = new URL('../node_modules/@expo-google-fonts/', import.meta.url);
const face = (d: string) => { const at = new URL(d + '/', dir); return readFileSync(new URL(readdirSync(at).find(x => x.endsWith('.ttf'))!, at)); };
/** How far the middle of a capital letter lies under the middle of its text box, in px. */
const low = (b: Buffer, size: number, padded: boolean) => {
  const t: Record<string, number> = {}; for (let i = 0; i < b.readUInt16BE(4); i++) t[b.toString('latin1', 12 + 16 * i, 16 + 16 * i)] = b.readUInt32BE(20 + 16 * i);
  const em = b.readUInt16BE(t.head + 18), cap = b.readInt16BE(t['OS/2'] + 88);
  const top = padded ? b.readInt16BE(t.head + 42) : b.readInt16BE(t.hhea + 4), bottom = padded ? b.readInt16BE(t.head + 38) : b.readInt16BE(t.hhea + 6);
  return size * ((top + bottom) / 2 - cap / 2) / em;
};
const FACES = ['manrope/800ExtraBold', 'plus-jakarta-sans/500Medium', 'plus-jakarta-sans/700Bold'];

test('with the extra room every face sits more than 1.3 px low at 14 px; without it, half a pixel', () => {
  for (const f of FACES) { const b = face(f); assert.ok(low(b, 14, true) > 1.3, f + ' ' + low(b, 14, true)); assert.ok(Math.abs(low(b, 14, false)) <= 0.55, f + ' ' + low(b, 14, false)); }
});
test('the room is taken away on Android only, and only where no line height places the words', () => {
  assert.deepEqual(evenFor({ fontSize: 14 }, 'android'), { includeFontPadding: false });
  for (const [s, os] of [[{ fontSize: 14, lineHeight: 20 }, 'android'], [{ includeFontPadding: true }, 'android'], [{ fontSize: 14 }, 'ios'], [{ fontSize: 14 }, 'web']] as const) assert.equal(evenFor(s, os), null);
});
test('every text of the app gets it, also one with its own font; other parts are not touched', () => {
  const Text = () => null, View = () => null, flat = (s: any): any => (Array.isArray(s) ? Object.assign({}, ...s.map(flat)) : s || {});
  const make = withSkyFont((type: unknown, props: any) => ({ type, props }), t => t === Text, flat, 'android', () => true);
  const st = (p: any) => flat(make(Text, p).props.style);
  assert.deepEqual(st({ style: { fontWeight: '700' } }), { fontWeight: 'normal', fontFamily: 'PlusJakartaSans-Bold', includeFontPadding: false });
  assert.deepEqual(st({ style: { fontFamily: 'Outfit' } }), { fontFamily: 'Outfit', includeFontPadding: false });
  const own = { style: { fontFamily: 'Manrope', lineHeight: 28 } }, box = { style: { flex: 1 } };
  assert.equal(make(Text, own).props, own); assert.equal(make(View, box).props, box);
});
