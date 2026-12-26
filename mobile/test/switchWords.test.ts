// A Toggle draws only the switch: its words are for screen readers. Standing alone, people see a switch without knowing what it does. Use ToggleRow there.
import { test } from 'node:test'; import assert from 'node:assert'; import fs from 'node:fs'; import path from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const SRC = path.join(import.meta.dirname, '../src');
const BESIDE = ['GamesHub.tsx', 'ThemeStudio.tsx', 'Loops.tsx', 'ConsentGate.tsx', 'Balance.tsx', 'B12.tsx', 'AdLeadForm.tsx'];      // the words stand in front of it or above it
test('every switch has words on the screen', () => {
  const bad = (fs.readdirSync(SRC, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx') && !BESIDE.includes(path.basename(f)))
    .flatMap(f => __RFS(path.join(SRC, f), 'utf8').split('\n').flatMap((l, i) => (/^\s*<C?Toggle /.test(l) && /label=/.test(l) ? [`${f}:${i + 1}`] : [])));
  assert.deepEqual(bad, []);
});
