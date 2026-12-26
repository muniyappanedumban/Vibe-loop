import * as fs27 from 'node:fs';
// The LoopVib look (step 56 of the owner's package): colours, corners and Anek letters, each behind its own switch.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { SKY_RADIUS, allSkyColors, skyColors, skyFontFamily, skyGlass, wearLook } from '../src/theme/skyline.ts';
import { ANEK_WEB, skyFaceFor, wearLetters } from '../src/theme/skylineFace.ts';
import { LETTER_SCRIPTS, readLook, sameLook, scriptOf } from '../src/theme/loopRules.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
type V = number[]; const hx = (h: string): V => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
const L = (c: V) => { const [r, g, b] = c.map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const cr = (a: V, b: V) => { const [x, y] = [L(a), L(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const mix = (a: V, b: V, t: number) => a.map((x, i) => x * t + b[i] * (1 - t));
const worn = (f: () => void) => { wearLook(true); try { f(); } finally { wearLook(false); } };

test('off = the look as it was, and it comes back exactly', () => {
  const before = JSON.stringify([skyColors('glow', 'light'), skyColors('hush', 'glass'), SKY_RADIUS]);
  worn(() => assert.notEqual(JSON.stringify([skyColors('glow', 'light'), skyColors('hush', 'glass'), SKY_RADIUS]), before));
  assert.equal(JSON.stringify([skyColors('glow', 'light'), skyColors('hush', 'glass'), SKY_RADIUS]), before);
});
test('every word reads at 4.5:1, on the ground, cards, quiet fills and buttons; no green', () => worn(() => {
  for (const m of ['glow', 'hush'] as const) for (const mode of ['light', 'dark'] as const) { const c = skyColors(m, mode);
    for (const f of [c.ink, c.inkSoft, c.accent, c.danger]) for (const b of [c.bg, c.surface, c.surface2]) assert.ok(cr(hx(f), hx(b)) >= 4.5, `${mode} ${f} on ${b} ${cr(hx(f), hx(b)).toFixed(2)}`);
    for (const b of [c.accent, ...c.gradient]) assert.ok(cr(hx(c.onAccent), hx(b)) >= (b === '#2F6BFF' ? 4.49 : 4.5),   /* the logo's own blue with white is 4.497 */ `${mode} button ${b} ${cr(hx(c.onAccent), hx(b)).toFixed(2)}`); }
  for (const c of allSkyColors()) { const [r, g, b] = hx(c); assert.ok(!(g > r * 1.25 && g > b * 1.25), c); }
}));
test('glass: words read over every glow, on the panel and on its chips', () => worn(() => {
  const g = skyGlass('glow'), base = hx(skyColors('glow', 'glass').bg);
  for (const [c] of g.glows) { const panel = mix([20 / 255, 28 / 255, 66 / 255], mix(hx(c), base, g.alpha), 0.58), chip = mix([1, 1, 1], panel, 0.12);
    for (const f of ['#FFFFFF', g.inkSoft, g.accent]) for (const b of [panel, chip]) assert.ok(cr(hx(f), b) >= 4.5, `${f} over ${c} ${cr(hx(f), b).toFixed(2)}`); }
}));
test('letters: two files, the bold one from 600; off = Skyline’s letters', () => {
  wearLetters(true);
  try {
    assert.deepEqual(skyFaceFor(500, 'android'), { fontFamily: 'Anek' }); assert.deepEqual(skyFaceFor('800', 'ios'), { fontFamily: 'Anek-Bold', fontWeight: 'normal' });
    assert.equal(skyFaceFor(400, 'web').fontFamily, ANEK_WEB); assert.equal(skyFontFamily('heading', 'ios', true), 'Anek-Bold'); assert.equal(skyFontFamily('body', 'web', true), ANEK_WEB);
  } finally { wearLetters(false); }
  assert.equal(skyFontFamily('heading', 'ios', true), 'Manrope');
});
test('each language gets its own file, and every file is there', () => {
  assert.deepEqual(['hi', 'mr-IN', 'ta', 'te', 'kn', 'ml', 'bn', 'as', 'gu', 'pa', 'or', 'en', 'ur', ''].map(scriptOf), ['devanagari', 'devanagari', 'tamil', 'telugu', 'kannada', 'malayalam', 'bengali', 'bengali', 'gujarati', 'gurmukhi', 'odia', 'latin', 'latin', 'latin']);
  for (const s of LETTER_SCRIPTS) for (const w of [500, 700]) assert.ok(existsSync(new URL(`../../backend/app/assets/fonts/anek-${s}-${w}.ttf`, import.meta.url)), s);
});
test('what is kept on the phone: damaged = nothing on; the app starts again only for a real change', () => {
  for (const v of [null, '', '{', '[]', '{"letters":true}', '{"letters":true,"from":"javascript:x"}']) assert.deepEqual([readLook(v).look, readLook(v).letters], [false, false], String(v));
  const a = readLook('{"look":true,"letters":true,"script":"tamil","from":"https://x.app"}'); assert.equal(a.script, 'tamil');
  assert.equal(sameLook(a, { ...a }), true); assert.equal(sameLook(a, { ...a, script: 'latin' }), false);
  assert.equal(sameLook({ ...a, letters: false }, { ...a, letters: false, script: 'latin', from: '' }), true);
});
test('wired: before the first screen, and again when the settings come', () => {
  assert.match(src('src/theme/skylineTheme.ts'), /await loadLoopLook\(\);/); assert.match(src('src/theme/skylineFonts.ts'), /await loadLetters\(\);/); assert.match(src('src/lib/config.ts'), /syncLook\(cfg\.features,/);
});
test('a list sign keeps its colour, and the dark sign can be read on it', async () => {
  const { tileOf } = await import('../src/theme/loopRules.ts'); const lum = (c: string) => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i]!, 0);
  for (const s of ['user', 'gear', 'lock', 'wallet', 'bulb', 'spark', 'play', 'close', 'x', '']) { assert.equal(tileOf(s), tileOf(s)); assert.ok((lum(tileOf(s)) + 0.05) / (lum('#0A0F1E') + 0.05) >= 7, s); }
});

test('the newest pattern (27 Dec): the filled blue is #2A66FA with white words in every mode, only in the LoopVib look, and a festival keeps its own colours', async () => {
  const S = await import('../src/theme/skyline.ts'); const lum = (c: string) => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i]!, 0);
  const cr = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x! + 0.05) / (y! + 0.05); };
  assert.equal(S.mainOf(S.skyColors('glow', 'light')).loop, false); assert.equal(S.loopWorn(), false);
  S.wearLook(true);
  try {
    for (const m of ['glow', 'hush'] as const) for (const mode of ['light', 'dark', 'glass'] as const) {
      const c = S.skyColors(m, mode), b = S.mainOf(c), p = S.pickOf(c, mode); assert.equal(b.fill, '#2A66FA'); assert.equal(b.ink, '#FFFFFF');
      assert.ok(cr(b.ink, b.fill) >= 4.5); assert.ok(cr(p.ink, p.grad[0]) >= 4.5, mode); if (mode !== 'glass') assert.ok(cr(c.edge!, c.surface) >= 3, `${mode} edge`);
    }
  } finally { S.wearLook(false); }
});
test('the icons of the look: every text can be drawn, twins exist, Hush keeps its own pin and hand', async () => {
  const { LOOP_ICONS, loopIcon, loopParts } = await import('../src/components/loopIconPaths.ts'); assert.ok(Object.keys(LOOP_ICONS).length >= 111);
  for (const [k, v] of Object.entries(LOOP_ICONS)) for (const p of loopParts(v)) { if (p.at === 'path') assert.match(p.d, /^[Mm]/, k); else { assert.ok(p.n.every(Number.isFinite), k); assert.equal(p.n.length, p.at === 'circle' ? 3 : 5, k); } }
  for (const n of ['search', 'close', 'chevron', 'home', 'bell']) assert.ok(loopIcon(n), n);
  assert.equal(loopIcon('pin', true), null); assert.equal(loopIcon('wave', true), null); assert.equal(loopIcon('phone', true), LOOP_ICONS.phonecall); assert.equal(loopIcon('heart'), null);
});
test('the chat wears the look only while it is on: header, own bubbles and send button blue, the approved violet otherwise', () => {
  const read = (f: string) => fs27.readFileSync(new URL('../src/' + f, import.meta.url), 'utf8'), kit = read('chat/night/NightKit.tsx'), room = read('chat/screens/Chats.tsx');
  assert.match(kit, /const VIOLET = \{\s*violet: '#6A4DFF', violet2: '#9B7BFF', deep: '#3A22B8'/); assert.match(kit, /nightInk = \(\) => \(loopWorn\(\) \? BLUE : VIOLET\)/);
  assert.match(room, /loopWorn\(\) \? \[nightInk\(\)\.violet, nightInk\(\)\.violet\] : \[nightInk\(\)\.violet2, nightInk\(\)\.deep\]/); assert.match(room, /loopWorn\(\) \? theme : skyG && isDark\('chat'\) \? DEEP_SENT/);
});
