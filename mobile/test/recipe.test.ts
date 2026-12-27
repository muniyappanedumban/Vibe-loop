import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { STRENGTHS, lensWith, parseLens, recipeOf } from '../src/lib/recipe.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL(p, import.meta.url), 'utf8'); const R = (look: string, strength: any) => ({ look, strength });

test('off, no recipe, another lens or a bad strength: the lens exactly as before', () => {
  assert.equal(lensWith('warm', R('warm', 0.4), false), 'warm'); assert.equal(lensWith('warm', undefined, true), 'warm'); assert.equal(lensWith('warm', R('cool', 0.4), true), 'warm'); assert.equal(lensWith(null, R('warm', 0.4), true), null); assert.equal(lensWith('none', R('none', 0.4), true), 'none');
  for (const n of [0, 0.19, 1, 1.5, NaN, Infinity, '0.4', null, undefined]) assert.equal(lensWith('warm', R('warm', n), true), 'warm');
  assert.equal(lensWith('warm@0.2', R('warm@0.2', 0.4), true), 'warm@0.2');
});
test('a weakened lens is drawn at its strength, never stronger', () => { for (const n of [0.2, 0.45, 0.8]) assert.deepEqual(parseLens(lensWith('warm', R('warm', n), true)), { key: 'warm', strength: n }); });
test('anything odd after the sign is full strength', () => { assert.deepEqual(parseLens('warm'), { key: 'warm', strength: 1 }); for (const x of ['', ' ', 'x', '0', '2', '-1', 'NaN', 'Infinity']) assert.deepEqual(parseLens(`warm@${x}`), { key: 'warm', strength: 1 }); for (const n of [null, undefined, '']) assert.equal(parseLens(n as any).strength, 1); });
test('what Create sends: only when on, for a real lens, below full', () => {
  assert.deepEqual(recipeOf('warm', 0.4, true), { recipe: R('warm', 0.4) }); assert.deepEqual(recipeOf('warm', 0.404, true), { recipe: R('warm', 0.4) });
  for (const a of [['warm', 0.4, false], ['none', 0.4, true], ['warm', 1, true], ['warm', 0.1, true], ['warm', NaN, true]] as any[]) assert.deepEqual(recipeOf(...(a as [string, number, boolean])), {});
  assert.equal(STRENGTHS.at(-1), 1); assert.ok(STRENGTHS.every(n => n >= 0.2 && n <= 1));
});
// Read from the source (screens can't be rendered in node).
test('the switch must be exactly true', () => { const c = read('../src/lib/config.ts'); assert.equal((c.match(/lookRecipes === true/g) ?? []).length, 2); assert.match(read('../../backend/app/look_recipe.py'), /BASE\["features"\]\["lookRecipes"\] = False/); });
test('every place that draws a Drop or Blink with its lens uses lensOf', () => {
  for (const f of ['Hub', 'Discover', 'Money', 'Chains', 'Social', 'PostMedia', 'Micro']) { const s = read(`../src/screens/${f}.tsx`); assert.match(s, /lensOf\(/, f); assert.doesNotMatch(s, /lens=\{(p|f|sp)\.lens\}/, f); }
});
test('one place draws it, as opacity over the same lens', () => { const s = read('../src/components/Lens.tsx'); assert.match(s, /strength < 1 \? <View pointerEvents="none" style=\{\[StyleSheet\.absoluteFill, \{ opacity: strength \}\]\}>/); assert.equal((s.match(/parseLens\(/g) ?? []).length, 1); });
test('Create: the plain lens key is always what is sent; a new lens starts at full strength; the preview shows what will be drawn', () => {
  const s = read('../src/screens/Studio.tsx'); assert.equal((s.match(/lens: lens === 'none' \? (null|undefined) : lens, \.\.\.\(local[^)]*\? recipeOf\(lens, power, looks\) : \{\}\)/g) ?? []).length, 5);
  assert.doesNotMatch(s, /lens: drawn|recipeOf\(drawn/); assert.equal((s.match(/lens=\{drawn\}/g) ?? []).length, 7);   // 3, the touch editor (simple LoopVib): its video and its photo, and the same two over the whole screen (snapFirst)
  for (const m of s.match(/setLens\((l\.key|p\.lens|lk\.lens)\);[^\n]{0,14}/g)!) assert.match(m, /setPower\(1\)/);
  assert.match(s, /\{looks && lens !== 'none' && local/);
});
