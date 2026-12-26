// The VibeMoji grid: the motion wrapper is the cell (takes the column width) and the tile fills it, so tiles are not dots.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const s = __RFS(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8');
test('VibeMoji grid cell: wrapper carries flex and the 20% cap, tile fills the wrapper', () => {
  assert.match(s, /emoji_grid_category_jump" trigger=\{cat\} style=\{s\.cellWrap\}>/);
  assert.match(s, /cellWrap: \{ flex: 1, maxWidth: '20%' \}/);
  assert.match(s, /cell: \{ width: '100%', aspectRatio: 1,/);
});
