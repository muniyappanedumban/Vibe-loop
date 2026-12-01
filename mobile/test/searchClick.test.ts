// vibeloop2: search click learning — only when /search/v3 sent a clickToken; position in "results"; errors ignored.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('click is sent only with a token', () => { const s = readFileSync(new URL('../src/screens/Connect.tsx', import.meta.url), 'utf8'); assert.match(s, /if \(v3\.clickToken\) call\('POST', '\/search\/click', \{ token: v3\.clickToken, pos: ri \}\)\.catch\(\(\) => \{\}\)/); });
