import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { applySkyline, skylineMode } from '../src/skyline.ts';

test('no Skyline unless the server switch is on for this person', () => {
  assert.equal(skylineMode(null), null); assert.equal(skylineMode({}), null);
  assert.equal(skylineMode({ features: { skyline: false }, appearance: { defaults: { social: 'glass' }, modes: { social: ['glass'] } } }), null);
});
test('the admin default is used only when it is an allowed mode; otherwise the browser decides', () => {
  const on = { skyline: true };
  assert.equal(skylineMode({ features: on }), 'auto');
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['light', 'dark', 'glass'] }, defaults: { social: 'glass' } } }), 'glass');
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['light', 'dark'] }, defaults: { social: 'glass' } } }), 'auto');   // glass switched off
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['dark'] }, defaults: { social: 'dark' } } }), 'dark');
  assert.equal(skylineMode({ features: on, appearance: { modes: { social: ['light', 'dark'] }, defaults: { social: 'system' } } }), 'auto');
});
test('it sets and clears data-skyline on <html>', () => {
  const root = { dataset: {} as DOMStringMap };
  applySkyline({ features: { skyline: true } }, root); assert.equal(root.dataset.skyline, 'auto');
  applySkyline({ features: { skyline: false } }, root); assert.equal(root.dataset.skyline, undefined);
});
test('the colours are the Glow tokens and the app reads /app-config once for motion and Skyline', () => {
  const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
  for (const c of ['#EAF2FF', '#2F6BFF', '#7C5CFF', '#0C1638', '#6FA8FF', '#A58BFF', '#0A0C1E']) assert.ok(css.includes(c), c);
  const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
  assert.match(app, /then\(c => \{ applyMotion\(c\); applySkyline\(c\); \}\)/);
});

test('glass: body text, muted text and links keep 4.5:1 on a frosted panel over the brightest glow', () => {
  const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
  const glass = css.slice(css.indexOf(':root[data-skyline="glass"]{')); const body = css.slice(css.indexOf(':root[data-skyline="glass"] body{'));
  const hex = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const lum = (c: number[]) => { const f = (v: number) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a: number[], b: number[]) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const mix = (a: number[], b: number[], t: number) => a.map((v, i) => v * (1 - t) + b[i] * t);
  const W = [255, 255, 255], base = hex('#0A0C1E');
  const glows = [...body.matchAll(/rgba\((\d+),(\d+),(\d+),(\.\d+)\)/g)].slice(0, 3).map(m => ({ c: [+m[1], +m[2], +m[3]], a: +m[4] }));
  assert.equal(glows.length, 3);
  const panelFill = +/--surface:rgba\(255,255,255,(\.\d+)\)/.exec(glass)![1], muted = +/--muted:rgba\(255,255,255,(\.\d+)\)/.exec(glass)![1];
  const link = hex(/--brand:(#[0-9A-Fa-f]{6})/.exec(glass)![1]);
  for (const g of glows) {
    const panel = mix(mix(base, g.c, g.a), W, panelFill);
    assert.ok(ratio(W, panel) >= 4.5, 'text'); assert.ok(ratio(mix(panel, W, muted), panel) >= 4.5, 'muted'); assert.ok(ratio(link, panel) >= 4.5, 'link');
  }
});

test('Skyline success colour is blue in light, dark, auto and glass (owner: no green)', () => {
  const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
  const sky = css.split('\n').filter(l => l.includes(':root[data-skyline'));
  for (const sel of [':root[data-skyline]{', ':root[data-skyline="dark"]{', ':root[data-skyline="auto"]{', ':root[data-skyline="glass"]{']) {
    const l = sky.find(x => x.includes(sel)); assert.ok(l, sel);
    const ok = /--ok:(#[0-9A-Fa-f]{6})/.exec(l.slice(l.indexOf(sel)))?.[1]; assert.ok(ok, sel + ' sets --ok');
    const [r, g, b] = [1, 3, 5].map(i => parseInt(ok.slice(i, i + 2), 16)); assert.ok(b > g && b > r, `${sel} --ok ${ok} is blue`);
  }
});
