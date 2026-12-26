// Dark mode (R94 dark shots, 2 Dec): bold texts without a colour fell back to black and vanished on dark cards (e.g. the post author's name).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync, statSync } from 'node:fs'; import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const root = new URL('../src/', import.meta.url).pathname;
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.tsx$/.test(f) ? [p] : []; });
test("no <Text style={{ fontWeight: '700' }}> without a colour token anywhere", () => {
  const bad = walk(root).filter(p => __RFS(p, 'utf8').includes("<Text style={{ fontWeight: '700' }}")).map(p => p.slice(root.length));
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
  const b = __RFS(join(root, 'components/BlinkStickers.tsx'), 'utf8'); assert.match(b, /<Text style=\{\{ fontWeight: '700', color: INK_ON_LIGHT \}\}>\{pct\}%/);
  assert.match(__RFS(join(root, 'theme/tokens.ts'), 'utf8'), /export const INK_ON_LIGHT = '#0E1838';/);
});

test('a text outside another text has a colour: without one the phone draws it black (local group messages, view-once messages, polls; vibeloop9, 13 Dec)', () => {
  const INSIDE = ['chat/smart.tsx', 'components/BlinkStickers.tsx', 'components/MojiText.tsx', 'components/SkyGlyph.tsx', 'screens/extras/B6.tsx'];      // pieces of a coloured Text, or an emoji alone
  const bad = walk(root).filter(p => !INSIDE.some(x => p.endsWith(x))).flatMap(p => __RFS(p, 'utf8').split('\n').flatMap((l, i) => [...l.matchAll(/<Text(\s[^>]*)?>/g)].flatMap(m => {
    const before = l.slice(0, m.index); if ((before.match(/<Text\b/g) ?? []).length > (before.match(/<\/Text>/g) ?? []).length) return [];
    const a = m[1] ?? '', st = /style=\{\{([^}]*)\}\}/.exec(a); return (st && !/color|\.\.\./i.test(st[1]!)) || (!a.includes('=') && !a.endsWith('/')) ? [`${p.slice(root.length)}: ${l.slice(m.index!, m.index! + 70)}`] : []; })));
  assert.deepEqual(bad.filter(b => !b.startsWith('screens/Hub.tsx: <Text key={j}')), []);
});
