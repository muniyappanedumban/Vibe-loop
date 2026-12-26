// R190 full rebuild: the Hush shared parts (chat/ui.tsx) take the same Skyline shapes as the kit, so every Hush screen follows it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const ui = readFileSync(new URL('../src/chat/ui.tsx', import.meta.url), 'utf8');
const body = (name: string) => { const i = ui.search(new RegExp(`export function ${name}[(<]`)); assert.ok(i > 0, name); const j = ui.indexOf('\nexport ', i + 10); return ui.slice(i, j < 0 ? undefined : j); };
for (const n of ['CHeader', 'CCard', 'CBtn', 'CChip', 'CRow', 'CInput', 'CSegmented', 'CToggle', 'CToggleRow']) test(`${n} has a Skyline shape`, () => {
  const b = body(n); assert.match(b, /useSkyline\('hush'\)/); assert.match(b, /sky\.(c|radius|space|type)\./);
});
test('Hush Skyline text is left-aligned in CHeader, CRow and CInput', () => { for (const n of ['CHeader', 'CRow', 'CInput']) assert.match(body(n), /textAlign: 'left'/); });
test('Hush Skyline buttons are one-line pills; a long title gets a second line before it is cut', () => { const b = body('CBtn'); assert.match(b, /sky\.radius\.pill/); assert.match(b, /numberOfLines=\{lines\}/); });
