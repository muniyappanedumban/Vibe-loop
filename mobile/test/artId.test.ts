import test from 'node:test'; import assert from 'node:assert/strict'; import { readdirSync, readFileSync } from 'node:fs'; import { join } from 'node:path';
// In a browser the first drawing with a name wins, also when its page is hidden. So a part that several pages use never writes a fixed name (lib/artId.ts).
test('parts used on many pages name their gradients and cut-outs for themselves', () => {
  const files = ['src/components', 'src/components/engines', 'src/lift', 'src/shop', 'src/navigation'].flatMap(d => readdirSync(d).filter(f => f.endsWith('.tsx')).map(f => join(d, f))); let seen = 0;
  for (const f of files) for (const [all] of readFileSync(f, 'utf8').matchAll(/<(?:LinearGradient|RadialGradient|ClipPath|Mask|Pattern)\b[^>]*?\bid=(?:"[^"]*"|\{[^}]*\})/g)) { seen++; assert.doesNotMatch(all, /id="/, `${f}: ${all}`); }
  assert.ok(seen > 8, String(seen));
});
test('the warm top of the shop and travel pages and Lift\'s sky use such a name', () => {
  for (const f of ['src/components/WarmLook.tsx', 'src/lift/look.tsx']) assert.match(readFileSync(f, 'utf8'), /useArtId\(/, f);
});
