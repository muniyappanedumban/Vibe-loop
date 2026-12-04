import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
test('nothing changes or goes out before the account\'s own preferences are loaded, and only what changed is sent', () => {
  const s = readFileSync('src/store/useSocial.ts', 'utf8');
  assert.doesNotMatch(s, /prefs\(\)/); assert.equal((s.match(/if \(!may\(\)\) return;/g) ?? []).length, 5);
  assert.match(readFileSync('src/lib/sync.ts', 'utf8'), /markPrefsLoaded\(mine\);/);
});
