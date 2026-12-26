import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { KEEP_MS, staleUnsent, unsentOf } from '../src/lib/unsentRules.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const now = 100 * 86_400_000; const it = (id: string, account: string, age: number) => ({ id, account, at: now - age });
test('only old things of an account that is gone are deleted', () => {
  const all = [it('a', 'here', KEEP_MS * 2), it('b', 'gone', KEEP_MS + 1), it('c', 'gone', KEEP_MS), it('d', 'none', KEEP_MS * 2)];
  assert.deepEqual(staleUnsent(all, ['here'], now), ['b']); assert.equal(unsentOf(all, 'gone'), 2); assert.equal(unsentOf(all, null), 0);
});
test('a refused renewal deletes the unsent things (a revoke cannot be told from an expiry yet); every sign-out button asks first', () => {
  const api = __RFS('src/lib/api.ts', 'utf8');
  assert.doesNotMatch(api, /forgetAccount\(activeId, true\)/); assert.match(api, /if \(!keep\) purgeOutbox/);
  for (const f of ['src/chat/screens/Me.tsx', 'src/chat/screens/HushSettings.tsx', 'src/screens/Extras.tsx'])
    for (const line of __RFS(f, 'utf8').split('\n').filter(l => /onPress=.*(signOut\(|signOutEverywhere\(|forgetAccount\()/.test(l))) assert.match(line, /maySignOut\(/, `${f}: ${line.trim().slice(0, 90)}`);
});
