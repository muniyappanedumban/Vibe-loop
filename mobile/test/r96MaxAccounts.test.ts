// R96: the number of accounts the app shows and allows comes from the admin key limits.maxAccounts (5 only as the fallback).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('max accounts from config', () => { const s = readFileSync(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8'); assert.equal((s.match(/useLimit\('maxAccounts', MAX_ACCOUNTS\)/g) ?? []).length, 2); assert.ok(!/Account limit reached \(5\)/.test(s)); assert.ok(!/>= MAX_ACCOUNTS/.test(s)); });
