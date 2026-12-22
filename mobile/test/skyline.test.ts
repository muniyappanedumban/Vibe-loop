// R190 Skyline tokens: one shared file, no green anywhere (owner), readable text in every module and mode, glass only if allowed.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { allSkyColors, skyColors, skyFontFamily, skyGlass } from '../src/theme/skyline.ts';
import { skyMode } from '../src/theme/skylineMode.ts';

const rgb = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
const hue = (h: string) => { const [r, g, b] = rgb(h); const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; if (!d) return -1;
  const x = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; return (x * 60 + 360) % 360; };
const sat = (h: string) => { const [r, g, b] = rgb(h); const mx = Math.max(r, g, b), mn = Math.min(r, g, b); return mx ? (mx - mn) / mx : 0; };
const lum = (h: string) => { const [r, g, b] = rgb(h).map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('no green anywhere (owner)', () => {
  const green = allSkyColors().filter(c => sat(c) > 0.25 && hue(c) >= 75 && hue(c) <= 165);
  assert.deepEqual(green, []);
});

test('text reads in every module and solid mode (4.5:1 on the ground and on cards)', () => {
  for (const m of ['glow', 'hush'] as const) for (const mode of ['light', 'dark'] as const) {
    const c = skyColors(m, mode);
    for (const [fg, bg] of [[c.ink, c.bg], [c.ink, c.surface], [c.inkSoft, c.bg], [c.inkSoft, c.surface]] as const)
      assert.ok(contrast(fg, bg) >= 4.5, `${m} ${mode}: ${fg} on ${bg} is ${contrast(fg, bg).toFixed(2)}`);
    assert.ok(contrast(c.onAccent, c.accent) >= 3, `${m} ${mode}: button text on accent`);
  }
});

test('mode: glass when the person chose glass (the server only offers it with Skyline); otherwise light or dark', () => {
  assert.equal(skyMode('glass', false), 'glass');
  assert.equal(skyMode('dark', true), 'dark');
  assert.equal(skyMode('system', false), 'light');
});

test('one shared file: the hook reads features.skyline strictly and returns null while OFF', () => {
  const h = readFileSync(new URL('../src/theme/skylineHooks.ts', import.meta.url), 'utf8');
  assert.match(h, /useSwitch\('skyline'\)/); assert.match(h, /if \(!on\) return null;/);
});

test('fonts: native gets no family until the files are loaded (no iOS warning); web gets the CSS stack', () => {
  assert.equal(skyFontFamily('heading', 'ios', false), undefined);
  assert.equal(skyFontFamily('body', 'android', false), undefined);
  assert.equal(skyFontFamily('heading', 'ios', true), 'Manrope');
  assert.match(skyFontFamily('body', 'web', false) ?? '', /Plus Jakarta Sans/);
});

test('global theme: boot applies Skyline only while the saved switch is on; config changes reload once', () => {
  const boot = readFileSync(new URL('../index.ts', import.meta.url), 'utf8'), cfg = readFileSync(new URL('../src/lib/config.ts', import.meta.url), 'utf8');
  assert.match(boot, /if \(sky\) \{ applyTheme\(skylineTheme\(\)\); applyAppearance\(m\); skylineSoftInk/);
  assert.match(boot, /else \{ applyTheme\(dressed\(t\)\); applyAppearance\(m\); \}/);
  assert.match(cfg, /syncSkyline\(\(cfg\.features as any\)\?\.skyline === true\)/);
});

test('glass reads: soft text and the glass accent on the frosted panel stay at 4.5:1 over every glow at its painted strength', () => {
  const hx = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  const mix = (a: number[], b: number[], t: number) => a.map((x, i) => x * t + b[i] * (1 - t));
  const L = (c: number[]) => { const [r, g, b] = c.map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const cr = (a: number[], b: number[]) => { const [x, y] = [L(a), L(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const W = [1, 1, 1];
  for (const m of ['glow', 'hush'] as const) {
    const g = skyGlass(m), base = hx(skyColors(m, 'glass').bg);
    for (const [c] of g.glows) {
      const panel = mix(W, mix(hx(c), base, g.alpha), 0.13), soft = mix(W, panel, 0.8);
      assert.ok(cr(soft, panel) >= 4.5, `${m} soft text over ${c}: ${cr(soft, panel).toFixed(2)}`);
      assert.ok(cr(hx(g.accent), panel) >= 4.5, `${m} accent over ${c}: ${cr(hx(g.accent), panel).toFixed(2)}`);
    }
  }
});
test('nothing saved yet = the server default (ON), so a new person is not reloaded on the sign-in page', () => {
  const s = readFileSync(new URL('../src/theme/skylineTheme.ts', import.meta.url), 'utf8');
  assert.match(s, /export const SKYLINE_UNSAVED = true;/); assert.match(s, /v === null \? SKYLINE_UNSAVED : v === '1'/);
  assert.match(readFileSync(new URL('../../backend/app/config_resolver.py', import.meta.url), 'utf8'), /BASE\["features"\]\["skyline"\] = True/);   // the two defaults move together
});

test('glass over a home picture: the scrim keeps text and soft text at 4.5:1 even over pure white (vl7 22 Dec)', async () => {
  const { readFileSync } = await import('node:fs');
  const s = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  const m = s.match(/const GLASS_SCRIM = 'rgba\((\d+),(\d+),(\d+),([\d.]+)\)'/); assert.ok(m, 'GLASS_SCRIM');
  const [r, g, b, a] = m!.slice(1).map(Number); const mix = (x: number[], y: number[], k: number) => x.map((v, i) => v * (1 - k) + y[i] * k);
  const under = mix(mix([255, 255, 255], [r, g, b], a), [255, 255, 255], 0.13);            // picture (white), scrim, then the 13% glass fill
  const L = (c: number[]) => { const f = (v: number) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (x: number[], y: number[]) => { const [p, q] = [L(x), L(y)].sort((u, v) => v - u); return (p + 0.05) / (q + 0.05); };
  assert.ok(ratio([255, 255, 255], under) >= 4.5); assert.ok(ratio(mix(under, [255, 255, 255], 0.8), under) >= 4.5);
});
