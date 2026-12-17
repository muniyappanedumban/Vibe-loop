// R67 (vibeloop2 4eb81b4a): /app-config picks device:<android|ios|web> and appver:<x.y.z> layers from x-platform and x-app-version.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('every request names its platform and app version', () => {
  const s = __RFS(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  assert.match(s, /'x-app-version': APP_VERSION, \.\.\.\(Platform\.OS !== 'web' \|\| path\.startsWith\('\/learn-route'\) \? \{ 'x-platform': Platform\.OS \}/);   // web: only for Learn Route, which opens for the app and the web apart
});
