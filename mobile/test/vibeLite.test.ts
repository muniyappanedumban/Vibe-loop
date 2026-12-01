// LOST restored (task/214): Vibe Lite + Vibe Safe, each behind its own switch (OFF); Lite's saved settings are per account.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
const read = (p: string) => fs.readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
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
  const l = read('lib/vibeLite.ts'); assert.match(l, /onFinishHydration/); assert.match(l, /st\.activeId !== prev\.activeId\) loadVibeLite\(\)/); assert.match(l, /if \(prev\?\.saved\) \{ set\(\{ on: true \}\); return null; \}/);
  assert.match(read('screens/Extras.tsx'), /else restoreIfOff\(false\)/);
});
