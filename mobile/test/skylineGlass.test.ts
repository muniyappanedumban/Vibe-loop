// R190 glass panel: fill and border from the glass tokens; a blur only on web (no blur package on the phone yet).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/theme/skylineGlass.ts', import.meta.url), 'utf8');
test('glass card: tokens for fill and border, backdrop blur on web, a clipped panel for the phone blur', () => {
  assert.match(src, /backgroundColor: g\.fill, borderColor: g\.line, borderWidth: 1, shadowOpacity: 0, overflow: 'hidden'/);
  assert.match(src, /\.\.\.\(web \? \{ backdropFilter: `blur\(\$\{g\.blur\}px\)`/);
  const ui = readFileSync(new URL('../src/chat/ui.tsx', import.meta.url), 'utf8');
  assert.equal((ui.match(/s\.card, shape, glass, lone && s\.lone, style\]/g) ?? []).length, 2);
});

test('blur strength: the token px to expo-blur 0-100', async () => {
  const { blurIntensity } = await import('../src/theme/glassMath.ts');
  assert.deepEqual([blurIntensity(20), blurIntensity(0), blurIntensity(80), blurIntensity(-3)], [50, 0, 100, 0]);
});
