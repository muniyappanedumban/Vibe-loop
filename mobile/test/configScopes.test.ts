// R67 (vibeloop2 4eb81b4a): /app-config picks device:<android|ios|web> and appver:<x.y.z> layers from x-platform and x-app-version.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('every request names its platform and app version', () => {
  const s = readFileSync(new URL('../src/lib/api.ts', import.meta.url), 'utf8');
  assert.match(s, /'x-app-version': APP_VERSION, \.\.\.\(Platform\.OS !== 'web' \? \{ 'x-platform': Platform\.OS \}/);   // web: not until CORS allows X-Platform (vibeloop2)
});
