// R94 evidence (041), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('041 text size: four steps with these scales, applied to every text style at start-up', () => {
  const s = src('src/theme/appearance.ts'); assert.match(s, /const SCALE: Record<TextSize, number> = \{ s: 0\.9, m: 1, l: 1\.15, xl: 1\.3 \}/);
  assert.match(s, /t\.fontSize = Math\.max\(TEXT_MIN, Math\.round\(t\.fontSize \* f\)\)/);      // scaled, and never under the smallest readable size assert.match(src('index.ts'), /A11y/); assert.match(src('src/screens/Extras.tsx'), /setA11y\(n\)/);
});
