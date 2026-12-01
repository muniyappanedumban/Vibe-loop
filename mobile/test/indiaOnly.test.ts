// R90: India only — no country picker in the app.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('no country chooser', () => { const s = __RFS(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8'); assert.ok(!/apply\(\{ country:/.test(s)); assert.ok(!/United States|Singapore/.test(s)); assert.match(s, /Country: India/); });
