import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('the Growth page shows only the person’s own numbers, never a sample', () => {
  const s = readFileSync(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8'); const g = s.slice(s.indexOf('"app.screens.Extras.pulse_board"') - 1500, s.indexOf('feature="Audience map"'));
  assert.ok(g.length > 1500); assert.doesNotMatch(g, /sample/i); assert.doesNotMatch(g, /const hours = \[/); assert.match(g, /st\.posts\.filter\(p => p\.mine\)/); assert.match(g, /\/me\/best-times/);
});
