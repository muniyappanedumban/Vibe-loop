import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
const root = new URL('../src/', import.meta.url), files = (readdirSync(root, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx')), src = (f: string) => readFileSync(new URL(f, root), 'utf8');
test('a bar at the bottom keeps the design gap, and more where the phone has its own keys', () => {
  const body = src('lib/lowEdge.ts'); const f = new Function('gap', 'inset', 'return ' + body.match(/lowEdge = \([^)]*\) => ([^;]+);/)![1]) as (g: number, i: number) => number;
  assert.equal(f(24, 0), 24); assert.equal(f(24, 48), 56); assert.equal(f(40, 24), 40); assert.equal(f(10, NaN), 10);
  for (const p of ['components/ModuleSheet', 'components/PaySheet', 'screens/MakeCamera', 'screens/FaceTints', 'chat/night/NightKit', 'chat/CallPeople', 'chat/screens/GroupCall', 'chat/screens/Parity']) assert.match(src(p + '.tsx'), /\blow = useLowEdge\(\d+\)/, p);
  for (const p of ['chat/screens/Me', 'screens/Extras', 'screens/IconKitScreen']) assert.match(src(p + '.tsx'), /bottom: lowEdge\(24, ins\.bottom\)/, p);
});
test('a card in a chat with a fixed width still fits a narrow phone', () => {
  const bad = files.filter(f => src(f).split('\n').some(l => /alignSelf: me \? 'flex-end' : 'flex-start', width: \d{3}/.test(l) && !/width: \d{3}, maxWidth: '100%'/.test(l)));
  assert.deepEqual(bad, []);
});
