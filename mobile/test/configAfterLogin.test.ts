import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
// vibeloop9 fault 12 Dec: after sign-in the pre-login (English) config stayed until a reload. App refetches on token/account change.
test('App refetches config when the session token or account changes', () => {
  const s = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
  assert.match(s, /useSession\.subscribe\(\(n, p\) => \{ if \(n\.token && \(n\.token !== p\.token \|\| n\.activeId !== p\.activeId\)\) loadConfig\(\); \}\)/);
  assert.match(s, /sub\.remove\(\); stopAuth\(\);/);
});
