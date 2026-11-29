// The vault with the real session, chat store and account switch, in their own process (test/real/vault.mjs).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
test('the vault across real account switches', { timeout: 120_000 }, () => { const r = spawnSync(process.execPath, ['--no-warnings', fileURLToPath(new URL('./real/vault.mjs', import.meta.url))], { encoding: 'utf8', timeout: 110_000 }); assert.equal(r.status, 0, r.stdout + r.stderr); assert.ok((r.stdout.match(/^PASS /gm) ?? []).length >= 12, r.stdout); });
test('the app locks before another account is active', () => assert.match(readFileSync(new URL('../src/chat/vault.tsx', import.meta.url), 'utf8'), /^onLeave\(\(\) => useVault\.getState\(\)\.lock\(\)\);/m));
