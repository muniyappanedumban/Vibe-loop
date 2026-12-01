// R96: the number of accounts the app shows and allows comes from the admin key limits.maxAccounts (5 only as the fallback).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('max accounts from config', () => { const s = __RFS(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8'); assert.equal((s.match(/useLimit\('maxAccounts', MAX_ACCOUNTS\)/g) ?? []).length, 2); assert.ok(!/Account limit reached \(5\)/.test(s)); assert.ok(!/>= MAX_ACCOUNTS/.test(s)); });
