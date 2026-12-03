// R114 vault privacy (server vibeloop2 7ac432877): whatever is in this account's vault is marked on the server (PATCH /conv/{id} {vault})
// so notices and pushes never name it. Re-hung on the rebuilt vault store (fix/vault-rooms port): a subscription, not inside hide/unhide.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/chat/vault.tsx', import.meta.url), 'utf8');
test('only this account’s ready vault list is used; newly hidden chats are marked, taken-out ones unmarked', () => {
  assert.match(s, /call\('PATCH', `\/conv\/\$\{id\}`, \{ vault: on \}\)/);
  assert.match(s, /const savedIds = \(st: VaultState\) => \(st\.ready && st\.account === me\(\) \? st\.own\?\.ids \?\? \[\] : null\);/);
  assert.match(s, /for \(const id of now\) if \(!marked\.has\(id\)\) mark\(id, true\);/); assert.match(s, /for \(const id of was\) if \(!now\.includes\(id\) && marked\.has\(id\)\) mark\(id, false\);/);
});
test('offline or busy never blocks; a chat moved again meanwhile is re-sent with the latest state', () => {
  assert.match(s, /if \(!online\(\) \|\| busy\.has\(id\)\) return;/); assert.match(s, /const now = savedIds\(useVault\.getState\(\)\)\?\.includes\(id\) \?\? false; if \(now !== on\) mark\(id, now\);/);
});

import { byAccount } from '../src/lib/byAccount.ts';
test('two accounts in the same chat: what one has marked is not taken as marked for the other, also when its answer comes after the switch', () => {
  let me: string | null = 'A'; const m = byAccount(() => me); const who = me; me = 'B'; m.add('c1', who); assert.equal(m.has('c1'), false); m.add('c1'); m.delete('c1', who); assert.equal(m.has('c1'), true); me = 'A'; assert.equal(m.has('c1'), false);
  assert.match(s, /const marked = byAccount\(me\), busy = byAccount\(me\);/); assert.match(s, /busy\.delete\(id, who\); if \(me\(\) !== who\) return;/);
});
