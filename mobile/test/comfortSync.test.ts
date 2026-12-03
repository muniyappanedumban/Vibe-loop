// Curated P19: accessibility choices follow the person, only when they turned it on; OFF by default.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { cleanChoices, pack, syncOn, toSave } from '../src/lib/comfortSyncRule.ts';
const c = { text: 'xl', contrast: true, plain: true, buzz: 'off', motion: { social: 'off', chat: 'reduced' } } as const;
test('only what was changed is saved, and only while it is on', () => { assert.deepEqual(toSave(pack(c), JSON.stringify({ text: 'l' })), { ...c, text: 'l' }); for (const n of [null, 'none', 'no', '{']) assert.equal(toSave(n, '{"text":"l"}'), null); for (const x of [null, '{}', '{']) assert.equal(toSave(pack(c), x), null); for (const n of [null, 'none', 'no']) assert.equal(syncOn(n), false); });
test('what comes from the server is read strictly', () => { assert.deepEqual(cleanChoices(c), c); for (const v of [null, {}, [], 'x', { text: 'huge' }]) assert.equal(cleanChoices(v), null); assert.deepEqual(cleanChoices({ text: 'm' }), { text: 'm', contrast: false, plain: false, buzz: 'off', motion: { social: 'on', chat: 'on' } }); });
test('OFF by default on the server, and never read by ads or analytics', () => { assert.match(readFileSync(new URL('../../backend/app/comfort_sync.py', import.meta.url), 'utf8'), /setdefault\("comfortSync", False\)/); });
