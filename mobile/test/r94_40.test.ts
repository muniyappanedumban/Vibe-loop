// R94 evidence (40), vibeloop7: fails if the feature is removed.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../' + p, import.meta.url), 'utf8');
test('40 Professional: Account mode screen reads and saves /me/account-mode with general/professional/organisation', () => {
  const s = src('src/screens/AccountMode.tsx'); assert.match(s, /'general' \| 'professional' \| 'organisation'/); assert.match(s, /call<AM>\('GET', '\/me\/account-mode'\)/); assert.match(s, /call<AM>\('PUT', '\/me\/account-mode', body\)/);
  assert.match(src('src/screens/extras/index.ts'), /AccountMode/);
});
