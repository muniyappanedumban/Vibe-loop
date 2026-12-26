// R95 / audit-A switches are OFF when missing: never read through useFeature() (which is `!== false`).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const KEYS = ['smartFolders', 'catchUp', 'commentThreads', 'mentionSuggest', 'shareProfileCard', 'silentMessages', 'wellbeing'];
const root = new URL('../src/', import.meta.url).pathname;
const files = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? files(p) : /\.tsx?$/.test(f) ? [p] : []; });
test('no R95/audit-A switch is read through useFeature()', () => {
  for (const f of files(root)) { const s = __RFS(f, 'utf8'); for (const k of KEYS) assert.doesNotMatch(s, new RegExp(`useFeature\\(['"]${k}['"]\\)`), `${f}: ${k}`); }
});
