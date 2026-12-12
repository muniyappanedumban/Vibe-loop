// R190 glass panel: fill and border from the glass tokens; a blur only on web (no blur package on the phone yet).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/theme/skylineGlass.ts', import.meta.url), 'utf8');
test('glass card: tokens for fill and border, backdrop blur only on web', () => {
  assert.match(src, /backgroundColor: g\.fill, borderColor: g\.line, borderWidth: 1/);
  assert.match(src, /\.\.\.\(web \? \{ backdropFilter: `blur\(\$\{g\.blur\}px\)`/);
  const ui = readFileSync(new URL('../src/chat/ui.tsx', import.meta.url), 'utf8');
  assert.equal((ui.match(/s\.card, shape, glass, lone && s\.lone, style\]/g) ?? []).length, 2);
});
