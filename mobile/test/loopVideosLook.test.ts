// The LoopVib look on the Videos page (package step 69): worn only with features.loopLook, and never above a look A-D.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const page = src('src/screens/Social.tsx'), look = src('src/lib/videoLook.ts');

test('off = the page as it was; a picked look A-D goes first', () => {
  assert.match(page, /const loopV = useSwitch\('loopLook'\), wear = vlook \?\? \(loopV \? LOOP_VIDEO : null\);/);
  assert.match(page, /backgroundColor: wear\?\.ground \?\? '#000'/);
  assert.match(page, /^ {2}const vfont = useVideoFont\(\);/m);   // a line of its own, not inside the note above it
});
test('the page wears the package sizes, with bare icons and smaller words (owner 27 Dec)', () => {
  const at = look.indexOf('export const LOOP_VIDEO'); const loop = look.slice(at, look.indexOf('};', at));
  assert.ok(at > look.indexOf('export function lookStyle'));
  for (const w of ["backgroundColor: 'transparent'", "gap: 14, right: 8", "borderRadius: 40", "left: 16, right: 84, gap: 8", "fontSize: 16", "fontSize: 15", "#04071A"]) assert.ok(loop.includes(w), w);
});
test('what the page can do still follows the looks A-D only', () => {
  for (const w of ['hearIn', 'sideOn', 'rowOn']) { const line = page.split('\n').find(l => new RegExp(`const [^=]*\\b${w} =`).test(l)); if (line) assert.doesNotMatch(line.split('//')[0], /\bwear\b/, w); }
});
test('RAJI chat: the ring, one sentence and pills only with the look on; nothing left out', () => {
  const hero = src('src/components/RajiHero.tsx'), chat = src('src/screens/RjiAi.tsx'), mark = src('src/components/BrandMark.tsx');
  assert.match(hero, /loop = useSwitch\('loopLook'\)/); assert.match(hero, /if \(loop\) return[\s\S]*BrandRing[\s\S]*asks\.map[\s\S]*if \(compact\) return/);
  assert.match(hero, /\$\{title\}\. \$\{sub\}/); assert.match(mark, /line = '#fff'/);   // everywhere else the ring stays white
  assert.match(chat, /<Care \/>/);      // the line itself and its switch: rajiCareLine.test.ts
});
