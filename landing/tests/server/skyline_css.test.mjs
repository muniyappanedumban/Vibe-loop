// R190: the website's Skyline tokens (tokens.css, :root[data-skyline]) carry the Glow blue and no green. node --test; no build needed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { readFileSync } from 'node:fs';

test('Skyline block: blue accent, no green, dark follows the theme switch', async () => {
  const css = await readFile(new URL('../../src/styles/tokens.css', import.meta.url), 'utf8');
  const block = css.slice(css.indexOf(':root[data-skyline] {'), css.indexOf('@media (prefers-reduced-motion'));
  assert.ok(block.includes('--accent: #2f6bff')); assert.ok(block.includes(':root[data-skyline][data-theme="dark"]'));
  // what is declared (inside the braces): a selector may name the green it replaces
  const declared = [...block.matchAll(/\{([^}]*)\}/g)].map(m => m[1]).join('\n');
  assert.doesNotMatch(declared, /#(2bd9a8|d4ff3f|0a6448|3fd6a4)/i); assert.doesNotMatch(declared, /43 217 168|34 185 140|15 95 110/);
});

test('the lime and mint written straight into the hero, drawings and tiles are overridden under Skyline', () => {
  const css = readFileSync(new URL('../../src/styles/tokens.css', import.meta.url), 'utf8');
  for (const sel of ['.hero h1 .prism-text', '.pg-runner', '.pg-chip-t', '[fill="#d4ff3f" i]', '[fill="#2bd9a8" i]', '[stop-color="#2bd9a8" i]', '[style*="#2bd9a8" i]', '[style*="43 217 168"]', '[stroke*="43 217 168"]'])
    assert.ok(css.includes(':root[data-skyline] ' + sel), sel);
});

test('every Skyline phone picture the website lists is on disk as jpg and webp', () => {
  const src = readFileSync(new URL('../../src/lib/skyShots.ts', import.meta.url), 'utf8');
  const names = [...src.slice(src.indexOf('new Set(['), src.indexOf('])')).matchAll(/'([a-z0-9-]+)'/g)].map(m => m[1]);
  assert.ok(names.length >= 16);
  for (const n of names) for (const ext of ['jpg', 'webp']) assert.doesNotThrow(() => readFileSync(new URL(`../../public/screens/skyline/${n}.${ext}`, import.meta.url)), `${n}.${ext}`);
});
