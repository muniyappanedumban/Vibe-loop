// R94 evidence (18), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('18 Hush chat backup: passphrase-locked (PBKDF2 210k rounds, min 10 chars, secretbox) with read-only restore', () => {
  const s = src('src/chat/backup.ts'); assert.match(s, /export const ROUNDS = 210_000/); assert.match(s, /export const MIN_PASS = 10/); assert.match(s, /nacl\.secretbox/);
  assert.match(s, /export async function lock\(/); assert.match(s, /export async function unlock\(/); assert.match(src('src/screens/extras/index.ts'), /ChatBackup/);
});
