import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { KEEP_MS, RESUMABLE, toKeep, toOpen } from '../src/lib/resumeRules';
import { SENSITIVE } from '../src/lib/quietRules';
const note = JSON.stringify(toKeep('EditProfile', 'a', null, 1000));
test('the same account gets its screen back within half an hour', () => {
  assert.equal(toOpen(note, 'a', 2000), 'EditProfile');
  for (const [raw, who, now] of [[note, 'b', 2000], [note, null, 2000], [note, 'a', 1000 + KEEP_MS], [note, 'a', 5], ['{', 'a', 2000], [null, 'a', 2000], ['{"account":"a","name":"ChatRoom","at":1000}', 'a', 2000]] as const) assert.equal(toOpen(raw, who, now), null);
});
test('a screen that was just reopened is not remembered again', () => { assert.equal(toKeep('EditProfile', 'a', 'EditProfile', 1), null); assert.ok(toKeep('Drafts', 'a', 'EditProfile', 1)); });
test('only real screens, never a protected one or a chat', () => {
  const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8') + readFileSync(new URL('../src/screens/extras/index.ts', import.meta.url), 'utf8');
  for (const n of RESUMABLE) { assert.match(app, new RegExp(`\\b${n}\\b`)); assert.ok(!SENSITIVE.has(n), n); assert.ok(!/Chat|Hush|Pay/.test(n), n); }
});
test('every start uses up the old note, also one from a link or on the sign-in screen', () => {
  const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8'); assert.match(app, /then\(u => \{ void reopenLast\(\(\) => !u && !target && initial === root && /);
  const s = readFileSync(new URL('../src/lib/resumeScreen.ts', import.meta.url), 'utf8'); assert.ok(s.indexOf('removeItem(KEY);\n') < s.indexOf('free()) {') && /finally \{ tried = true; \}/.test(s));
});
test('OFF unless the switch is exactly true', () => assert.match(readFileSync(new URL('../src/lib/resumeScreen.ts', import.meta.url), 'utf8'), /resumeScreen === true/));
