// R90: India only — no country picker in the app.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('no country chooser', () => { const s = readFileSync(new URL('../src/chat/screens/Me.tsx', import.meta.url), 'utf8'); assert.ok(!/apply\(\{ country:/.test(s)); assert.ok(!/United States|Singapore/.test(s)); assert.match(s, /Country: India/); });
