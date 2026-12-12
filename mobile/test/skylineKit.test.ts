// R190 full rebuild: the shared kit (Header, Card, Btn, Chip, Section, Field, Row) draws the preview's layout when Skyline is on,
// from the Skyline tokens only, and keeps today's look when it is off. One place; screens do not make their own Sky* primitives.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
const ui = readFileSync(new URL('../src/components/UI.tsx', import.meta.url), 'utf8');
const body = (name: string) => { const i = ui.search(new RegExp(`export function ${name}[(<]`)); assert.ok(i > 0, name); const j = ui.indexOf('\nexport ', i + 10); return ui.slice(i, j < 0 ? undefined : j); };
for (const n of ['Header', 'Card', 'Btn', 'Chip', 'Section', 'Field', 'Row', 'Segmented', 'Toggle', 'ToggleRow']) test(`${n} has a Skyline shape`, () => {
  const b = body(n); assert.match(b, /useSkyline\('glow'\)/); assert.match(b, /sky\.(c|radius|space|type)\./);
});
test('Skyline text is left-aligned in Header, Section, Field and Row', () => { for (const n of ['Header', 'Section', 'Field', 'Row']) assert.match(body(n), /textAlign: 'left'/); });
test('Skyline buttons are pills with one line of text', () => { const b = body('Btn'); assert.match(b, /sky\.radius\.pill/); assert.match(b, /numberOfLines=\{sky \? 1 : undefined\}/); });
test('no screen or component declares its own SkyScreen/SkyHeader/SkyCard/SkyRow', () => {
  const walk = (d: URL): string[] => readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(new URL(e.name + '/', d)) : /\.tsx?$/.test(e.name) ? [new URL(e.name, d).pathname] : []);
  const bad = walk(new URL('../src/', import.meta.url)).filter(f => /export (function|const) Sky(Screen|Header|Card|Row|Section|Field|Btn)\b/.test(readFileSync(f, 'utf8')));
  assert.deepEqual(bad, []);
});
