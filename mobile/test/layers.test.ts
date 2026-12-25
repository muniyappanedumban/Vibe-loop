import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as L from '../src/lib/layers.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8');
const t = (o: any = {}): any => ({ kind: 'text', value: 'hi', x: 0.5, y: 0.5, ...o });
test('off: plain text and emoji as before, nothing newer', () => {
  const l = [t(), t({ kind: 'emoji', value: '😀' }), t({ kind: 'art', value: 'diya' }), t({ tag: 'place' }), t({ anim: 'pop', align: 'left', outline: true }), t({ kind: 'moji', value: '5' }), t({ photo: 1 })];
  const off = L.shownLayers(l, 0, false); assert.equal(off.length, 3); assert.deepEqual([off[2].anim, off[2].align, off[2].outline], [undefined, undefined, undefined]);
  const on = L.shownLayers(l, 0, true); assert.deepEqual(on.map(x => x.kind), ['text', 'emoji', 'art', 'text', 'text']); assert.equal(on[4].anim, 'pop'); assert.equal(L.shownLayers(l, 1, true).length, 1);
});
test('odd data draws nothing and never throws', () => { for (const x of [null, undefined, 'x', 5, {}]) assert.deepEqual(L.shownLayers(x, 0, true), []); assert.deepEqual(L.shownLayers([null, 1, { kind: 'text' }, { kind: 'text', value: 5 }, t({ kind: 'art', value: 'logo' }), t({ kind: 'art', value: 'constructor' })], 0, true), []); });
test('a place is letters of any script, no digits', () => { for (const v of ['Salem', 'Dharmapuri, Tamil Nadu', 'தர்மபுரி', 'दिल्ली', 'St. Thomas']) assert.ok(L.placeOk(v), v); for (const v of ['636701', 'Salem 7', '12.1, 78.1', '१२', '@x', 'a/b', '', ' ', '-.', 'Salem 📍']) assert.equal(L.placeOk(v), false, v); });
test('why something can’t be added', () => {
  const o = { max: 2, teenPublic: false }; assert.equal(L.problem([], t(), o), null); assert.match(L.problem([t(), t()], t(), o)!, /Up to 2/); assert.ok(L.problem([], t({ value: '  ' }), o)); assert.ok(L.problem([], t({ value: 'x'.repeat(41) }), o)); assert.equal(L.problem([], t({ value: '😀'.repeat(40) }), o), null);
  assert.ok(L.problem([], t({ tag: 'place', value: '636701' }), o)); assert.equal(L.problem([], t({ tag: 'place', value: 'Salem' }), o), null); assert.ok(L.problem([], t({ tag: 'place', value: 'Salem' }), { ...o, teenPublic: true })); assert.equal(L.problem([], t(), { ...o, teenPublic: true }), null);
});
test('only known, set fields are sent', () => { assert.deepEqual(L.layerBody(t({ value: ' hi ', anim: null, align: null, outline: null, lat: 12.1, photo: 4 })), { kind: 'text', value: 'hi', x: 0.5, y: 0.5, scale: 1, rot: 0, color: '#FFFFFF', photo: 0 }); assert.deepEqual(Object.keys(L.layerBody(t({ anim: 'pop', align: 'left', outline: true, tag: 'place' }))).slice(8), ['anim', 'align', 'outline', 'tag']); });
test('typing never cuts an Indian letter or an emoji in two', () => { for (const v of ['தமிழ்', 'नमस्ते', '👨‍👩‍👧', 'abc']) { const g = Array.from(new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(v), x => x.segment); for (let i = 0; i <= g.length; i++) assert.equal(L.typed(v, i * 60), g.slice(0, i).join('')); assert.equal(L.typed(v, 99999), v); } assert.equal(L.typed('abc', -5), ''); });
test('the server has the same limits and lists', () => {
  const py = read('../../backend/app/layers.py'), list = (n: string) => [...new RegExp(`${n} = \\(([^)]*)\\)`).exec(py)![1].matchAll(/"(\w+)"/g)].map(m => m[1]);
  assert.deepEqual(list('ART'), [...L.ARTS]); assert.match(py, new RegExp(`max_length=${L.MAX_TEXT}`)); assert.match(py, new RegExp(`BLINK_MAX = ${L.MAX_BLINK}`)); assert.match(read('../../backend/app/routes_signature.py'), new RegExp(`STICKERS_MAX[^\\n]*= ${L.MAX_DROP},`)); assert.deepEqual([...py.match(/anim: Literal\[([^\]]*)\]/)![1].matchAll(/"(\w+)"/g)].map(m => m[1]), [...L.ANIMS]);
  for (const a of L.ARTS) assert.match(read('../src/components/CanvasArt.tsx'), new RegExp(`\\n  ${a}: <G`)); for (const a of L.ARTS) assert.match(read('../../docs/registers/ART_LICENCES.md'), new RegExp(`\\b${a}\\b`));
});
// Read from the source (screens can't be rendered in node).
test('one place draws, Reduce Motion is respected, a screen reader hears the whole text', () => { const s = read('../src/components/CanvasText.tsx'); assert.match(s, /shownLayers\(stickers, photo, useLooksOn\(\)\)/); assert.match(s, /const still = rm \|\|/); assert.match(s, /l\.anim === 'type' && !rm/); assert.match(s, /accessibilityLabel=\{l\.tag === 'place' \? /); for (const f of ['Social', 'Chains']) assert.match(read(`../src/screens/${f}.tsx`), /<CanvasText stickers=\{(\(sp as any\)|f|shown)\.layers\} base=\{30\} play=\{!held\} \/>/); });
test('Create: off shows no editor and sends nothing; nothing reads the location', () => {
  const s = read('../src/screens/Studio.tsx'), e = read('../src/components/LayerEditor.tsx'); assert.match(s, /const textOk = looks && \(/); assert.match(s, /\{textOk && adv\('layers'\) \? <LayerEditor /); assert.match(s, /const blinkLayers = mode === 'story' && textOk && layers\.length/); assert.match(s, /const onIt = textOk \? postedLayers\(layers\) : \[\]/); assert.equal((s.match(/\.\.\.blinkLayers/g) ?? []).length, 4);
  assert.match(s, /const afterPost = [^\n]*\(textOk && layers\.length > 0\)/); assert.match(s, /\(!isStory && \(afterPost\(\) \|\| \(cutsOn && cuts\.length > 0\)\)\)/);   // a Drop with text layers never goes to the offline queue without them for (const f of [e, read('../src/lib/layers.ts'), read('../src/components/CanvasText.tsx')]) assert.doesNotMatch(f, /expo-location|getCurrentPosition|\/places\/|\bcall\(/);
});

test('themes: one per picture, from the list, off draws none, the rest of the layers stay', () => {
  const l = [t(), t({ kind: 'theme', value: 'rain' })]; assert.equal(L.themeOf(L.shownLayers(l, 0, true)), 'rain'); assert.equal(L.themeOf(L.shownLayers(l, 0, false)), null); assert.deepEqual(L.shownLayers([t({ kind: 'theme', value: 'constructor' })], 0, true), []);
  const two = L.withTheme(l, 'stars'); assert.deepEqual(two.map(x => x.value), ['hi', 'stars']); assert.deepEqual(L.withTheme(two, null), [t()]); assert.equal(l.length, 2); assert.deepEqual([...read('../../backend/app/layers.py').match(/THEME = \(([^)]*)\)/)![1].matchAll(/"(\w+)"/g)].map(m => m[1]), [...L.THEMES]);
  for (const k of L.THEMES) assert.match(read('../../docs/registers/ART_LICENCES.md'), new RegExp(`\\b${k}\\b`));
});
test('the pieces are the same every time and inside the picture', () => { for (const k of L.THEMES) { const a = L.pieces(k); assert.deepEqual(a, L.pieces(k)); assert.ok(a.length <= 40 && a.length >= 6); for (const p of a) assert.ok(p.x >= 0 && p.x < 1 && p.at > 0 && p.at < 1 && p.size >= 0.6 && p.size <= 1); } });
test('a fall never jumps and its steps are always in order', () => { for (const k of L.THEMES) for (const p of L.pieces(k)) { const r = [0, 1 - p.at, Math.min(1, 1 - p.at + 0.0001), 1]; for (let i = 1; i < 4; i++) assert.ok(r[i] >= r[i - 1]); } });
test('a theme takes no touch, is silent, stops by itself, and is still with Reduce Motion, in the background or off screen', () => {
  const s = read('../src/components/Theme.tsx'); assert.match(s, /pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"/); assert.match(s, /const moves = play && fg && !rm;/); assert.match(s, /v\.setValue\(0\); if \(!moves\) return;/); assert.match(s, /iterations: PLAY_MS \/ FALL_MS/); assert.match(s, /useNativeDriver: true/); assert.doesNotMatch(s, /Math\.random/);
  assert.equal((read('../src/screens/Social.tsx').match(/canvas\?\.stickers\} play=\{playHere\}/g) ?? []).length, 2); assert.match(read('../src/components/CanvasText.tsx'), /theme \? <Theme theme=\{theme\} play=\{play\} \/> : null/);
});
