// R190 #37: under Skyline the shared empty state is a centred icon tile over the words; without Skyline it is unchanged.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
const body = s.slice(s.indexOf('export function LoadState'), s.indexOf('export function LoadState') + 3500);
test('Skyline empty state: icon tile, centred words, staff art still first', () => {
  assert.match(body, /const emptyBody = empty \? \(sky/);
  assert.match(body, /borderRadius: sky\.radius\.tile, backgroundColor: sky\.c\.surface2/);
  assert.match(body, /textAlign: 'center' \}\]\}>\{empty\}/);
  assert.match(body, /\{mark \? <StateMark id=\{mark\} \/> : null\}\s*<View/);
});
test('without Skyline the empty state is the plain words, as before', () => {
  assert.match(body, /: <>\{mark \? <StateMark id=\{mark\} \/> : null\}<Text style=\{T\.small\}>\{empty\}<\/Text>\{next\}<\/>\) : null;/);
  assert.match(body, /return <Fx on kind="rise">\{emptyBody\}<\/Fx>;/);
});
