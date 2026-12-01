// LOST restored (task/214): Vibe Lite + Vibe Safe, each behind its own switch (OFF); Lite's saved settings are per account.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
test('Vibe Lite remembers per account and forgets on a switch', () => {
  const s = read('lib/vibeLite.ts');
  assert.match(s, /const keyFor = \(\) => `\$\{KEY0\}\.\$\{useSession\.getState\(\)\.activeId/); assert.match(s, /onLeave\(\(\) => useVibeLite\.setState\(\{ on: false \}\)\)/);
  assert.doesNotMatch(s, /AsyncStorage\.(get|set|remove)Item\(KEY[,)]/);
  assert.match(s, /features\.vibeLite === true/);
});
test('both entries are OFF unless their switch is exactly true', () => {
  const e = read('screens/Extras.tsx');
  assert.match(e, /\{liteOn \? <LiteCard \/> : null\}/); assert.match(e, /keep\('VibeSafe'\) && safeOn \?/); assert.match(e, /features\.vibeSafe === true/);
});
test('review (vibeloop5): no promise the app does not keep; Safe gated inside; Lite reloads per account, keeps originals, restores when VibeLoop turns it off', () => {
  assert.doesNotMatch(read('screens/VibeSafe.tsx'), /shows you where a chat link really goes/); assert.match(read('screens/VibeSafe.tsx'), /features\.vibeSafe === true/);
  const l = read('lib/vibeLite.ts'); assert.match(l, /onFinishHydration/); assert.match(l, /st\.activeId !== prev\.activeId\) loadVibeLite\(\)/); assert.match(l, /if \(litePlan\(prev, true\) === 'keep'\) \{ set\(\{ on: true \}\); return null; \}/);
  assert.match(read('screens/Extras.tsx'), /else restoreIfOff\(false\)/);
});
test('Lite behaviour: first ON saves, a second ON keeps the originals, OFF restores them (vibeloop5)', async () => {
  const { litePlan } = await import('../src/lib/litePlan.ts');
  let stored: any = null; const run = (on: boolean) => { const p = litePlan(stored, on); if (p === 'save') stored = { on: true, saved: { q: '1080p' } }; if (p === 'restore') stored = null; return p; };
  assert.equal(run(true), 'save'); assert.equal(run(true), 'keep'); assert.deepEqual(stored.saved, { q: '1080p' }); assert.equal(run(false), 'restore'); assert.equal(run(false), 'none');
  assert.match(read('lib/vibeLite.ts'), /useConfig\.subscribe\(c => \{[^\n]*vibeLite === true\) return; if \(useVibeLite\.getState\(\)\.on\) useVibeLite\.getState\(\)\.set\(false\)/);
});
