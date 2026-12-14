import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const r = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('boot fetches asked twice at once go through the shared getter (platform audit)', () => {
  assert.match(r('components/OurApps.tsx'), /sharedGet\(`family:\$\{who\.account\}:\$\{who\.n\}`/);
  assert.match(r('components/PromoSlot.tsx'), /sharedGet\(url, \(\) => call<any>\('GET', url\), 3000\)/);
  assert.match(r('lib/config.ts'), /sharedGet\('app-config', loadConfigNow, 0\)/);
});
