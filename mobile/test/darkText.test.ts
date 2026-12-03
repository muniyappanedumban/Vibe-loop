// Dark mode (R94 dark shots, 2 Dec): bold texts without a colour fell back to black and vanished on dark cards (e.g. the post author's name).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
const root = new URL('../src/', import.meta.url).pathname;
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.tsx$/.test(f) ? [p] : []; });
test("no <Text style={{ fontWeight: '700' }}> without a colour token anywhere", () => {
  const bad = walk(root).filter(p => readFileSync(p, 'utf8').includes("<Text style={{ fontWeight: '700' }}")).map(p => p.slice(root.length));
  assert.deepEqual(bad, []);
});

test('any style object with fontWeight 700 and no colour (e.g. {fontWeight:\'700\', flex: 1}) is caught too', () => {
  const re = /style=\{\{([^{}]*fontWeight: '700'[^{}]*)\}\}/g;
  // bold words INSIDE another Text inherit that Text's colour, which is right: markdown bold in chat/help, the demo code inside its sentence
  const NESTED = new Set(['chat/smart.tsx', 'screens/Hub.tsx', 'screens/Dpdp.tsx']);
  const bad = walk(root).flatMap(p => [...readFileSync(p, 'utf8').matchAll(re)].filter(m => !/\bcolor\b/.test(m[1])).map(() => p.slice(root.length)));
  const counts: Record<string, number> = {}; for (const b of bad) counts[b] = (counts[b] ?? 0) + 1;
  assert.deepEqual(Object.keys(counts).filter(f => !NESTED.has(f)), []);
  for (const f of NESTED) assert.ok((counts[f] ?? 0) <= 1, f);   // exactly the one nested bold each; a second one means a new unthemed text
});
test('text on surfaces that stay light in every theme uses the fixed dark ink (vibeloop7 read)', () => {
  const b = readFileSync(join(root, 'components/BlinkStickers.tsx'), 'utf8'); assert.match(b, /<Text style=\{\{ fontWeight: '700', color: INK_ON_LIGHT \}\}>\{pct\}%/);
  assert.match(readFileSync(join(root, 'theme/tokens.ts'), 'utf8'), /export const INK_ON_LIGHT = '#0E1838';/);
});
