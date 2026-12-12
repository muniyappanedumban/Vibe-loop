// R190: the website's Skyline tokens (tokens.css, :root[data-skyline]) carry the Glow blue and no green. node --test; no build needed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

test('Skyline block: blue accent, no green, dark follows the theme switch', async () => {
  const css = await readFile(new URL('../../src/styles/tokens.css', import.meta.url), 'utf8');
  const block = css.slice(css.indexOf(':root[data-skyline] {'), css.indexOf('@media (prefers-reduced-motion'));
  assert.ok(block.includes('--accent: #2f6bff')); assert.ok(block.includes(':root[data-skyline][data-theme="dark"]'));
  assert.doesNotMatch(block, /#(2bd9a8|d4ff3f|0a6448|3fd6a4)/i);
});
