import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PALETTES, PATTERNS, LOOK_COUNT, looksOn, parseLook, lookVars, contrast, mixHex, DEFAULT_LOOK } from '../src/looksModel.ts';
import { WEB_HOOKS } from '../src/configHooks.ts';
const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
const tok = (scheme: 'light' | 'dark', k: string) => { const block = scheme === 'light' ? css.slice(0, css.indexOf('@media')) : css.slice(css.indexOf('@media (prefers-color-scheme:dark)')); const h = block.match(new RegExp(`--${k}:(#[0-9a-f]{6}|#[0-9a-f]{3})\\b`))![1]; return h.length === 4 ? '#' + [...h.slice(1)].map(c => c + c).join('') : h; };
test('looks are OFF unless the admin switch is exactly true, and listed in WEB_HOOKS', () => {
  assert.equal(looksOn(undefined), false); assert.equal(looksOn({ 'adworks.looks': 'true' }), false); assert.equal(looksOn({ 'adworks.looks': true }), true);
  assert.ok(WEB_HOOKS.some(([k]) => k === 'adworks.looks'));
});
test('the default look changes nothing and matches today\'s colours', () => {
  assert.equal(lookVars(DEFAULT_LOOK), null); assert.deepEqual(parseLook(null), DEFAULT_LOOK); assert.deepEqual(parseLook('{"p":"x","t":"dots"}'), DEFAULT_LOOK); assert.deepEqual(parseLook('nope'), DEFAULT_LOOK);
  assert.equal(PALETTES[0].light, tok('light', 'brand')); assert.equal(PALETTES[0].dark, tok('dark', 'brand'));
  assert.deepEqual(parseLook('{"p":"neem","t":"dots"}'), { p: 'neem', t: 'dots' }); assert.ok(lookVars({ p: 'glow', t: 'dots' }));
  assert.ok(LOOK_COUNT >= 100); assert.equal(PATTERNS.length, 10);
});
for (const scheme of ['light', 'dark'] as const) test(`every palette passes WCAG AA in ${scheme} mode`, () => {
  const surface = tok(scheme, 'surface'), bg = tok(scheme, 'bg'), ink = tok(scheme, 'brand-ink');
  for (const p of PALETTES) { const b = scheme === 'light' ? p.light : p.dark;
    for (const [what, r] of [['link on surface', contrast(b, surface)], ['link on page', contrast(b, bg)], ['active nav', contrast(b, mixHex(surface, b, 0.14))], ['button text', contrast(ink, b)]] as const)
      assert.ok(r >= 4.5, `${p.key} ${scheme} ${what} ${r.toFixed(2)}`); }
});
test('the mark carries no old brand word', () => {
  assert.doesNotMatch(readFileSync(new URL('../src/brand.tsx', import.meta.url), 'utf8'), /dendo/i);
  assert.doesNotMatch(readFileSync(new URL('../src/looksModel.ts', import.meta.url), 'utf8'), /dendo/i);
});
