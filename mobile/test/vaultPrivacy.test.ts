// R114 vault privacy (server vibeloop2 7ac432877): moving a chat into or out of the Hidden Vault tells the server (PATCH /conv/{id}
// {vault}) so notices and pushes never name it. Ported from 6ceebff6c. Never blocks the vault; retried on the next load.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/chat/vault.tsx', import.meta.url), 'utf8');
test('hide marks the chat, unhide unmarks it, load re-marks anything not yet confirmed', () => {
  assert.match(s, /call\('PATCH', `\/conv\/\$\{id\}`, \{ vault: on \}\)/);
  assert.match(s, /hide: async id => \{[^\n]*mark\(id, true\); \}/); assert.match(s, /unhide: async id => \{[^\n]*mark\(id, false\); \}/);
  assert.match(s, /for \(const id of get\(\)\.saved\?\.ids \?\? \[\]\) if \(!marked\.has\(id\)\) mark\(id, true\);/);
});
test('offline or busy never blocks; a chat moved again meanwhile is re-sent with the latest state', () => {
  assert.match(s, /if \(!online\(\) \|\| busy\.has\(id\)\) return;/); assert.match(s, /const now = useVault\.getState\(\)\.saved\?\.ids\.includes\(id\) \?\? false; if \(now !== on\) mark\(id, now\);/);
});
