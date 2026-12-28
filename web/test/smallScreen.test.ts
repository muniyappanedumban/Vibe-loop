// 320 px (27 Dec): the rules that keep the Ads Manager readable on the smallest phone stay in index.css, and every table scrolls instead of cutting the page.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
const css = readFileSync(new URL('../src/index.css', import.meta.url), 'utf8');
test('tables outside .table-wrap scroll by themselves on a narrow screen', () => { assert.match(css, /@media \(max-width:560px\)\{table:not\(\.table-wrap table\)\{display:block;overflow-x:auto/); });
test('ad previews shrink to the screen instead of a fixed width', () => { assert.match(css, /\.preview__frame\{width:min\(300px,100%\)/); assert.match(css, /\.preview--wide \.preview__frame\{width:min\(560px,100%\)/); });
test('pictures never grow past their card', () => { assert.match(css, /img,video,canvas\{max-width:100%\}/); });
test('every table in a page is inside .table-wrap, or the fallback above must cover it', () => {
  const dir = new URL('../src/', import.meta.url); let bare = 0;
  for (const f of readdirSync(dir).filter(n => n.endsWith('.tsx'))) { const s = readFileSync(new URL(f, dir), 'utf8'); for (const m of s.matchAll(/<table[\s>]/g)) { const before = s.slice(Math.max(0, m.index! - 90), m.index!); if (!before.includes('table-wrap')) bare++; } }
  assert.ok(bare <= 1, `${bare} tables without .table-wrap: wrap them (the CSS fallback is for the one in pages.tsx until its owner wraps it)`);
});
