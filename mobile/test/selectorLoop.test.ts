// Skyline-on check 12 Dec #7: Hush Notifications crashed with React #185 because a store selector built a new array on every read.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = __RFS(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8');
test('tone list is built outside the store selector', () => {
  assert.doesNotMatch(src, /useConfig\(\s*\w+\s*=>\s*offeredTones\(/);
  assert.match(src, /useMemo\(\(\) => offeredTones\(raw\), \[raw\]\)/);
});
// vibeloop9, 14 Dec: Media library and Face tints went round until React stopped them (also the lens layer in the camera and one chat page).
test('no store selector in the app hands out a new list on every read', async () => {
  const { readdirSync } = await import('node:fs'); const root = new URL('../src/', import.meta.url); const bad: string[] = [];
  for (const f of readdirSync(root, { recursive: true }) as string[]) {
    if (!/\.tsx?$/.test(f)) continue;
    __RFS(new URL(f, root), 'utf8').split('\n').forEach((l, i) => {
      if (/\buse(?!Shallow)[A-Z]\w*\(\w+ => (?:offered\(\w+\.cfg|queueOf\(\w+\)\.items\.filter|\w+(?:\.\w+|\[\w+\])* \?\? \[\]\))/.test(l)) bad.push(`${f}:${i + 1}`); });
  }
  assert.deepEqual(bad, []);
});
