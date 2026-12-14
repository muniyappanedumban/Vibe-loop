import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
// vl9 device check 13 Dec: no green under Skyline in Hush (pill, + button, sent bubbles, mic, BubbleMoji tick).
const theme = readFileSync(new URL('../src/theme/skylineTheme.ts', import.meta.url), 'utf8');
const moji = readFileSync(new URL('../src/chat/bubblemoji.ts', import.meta.url), 'utf8');
test('Skyline remaps the Hush teal gradient and colours', () => {
  assert.match(theme, /CC\.aqua = h\.accent/);
  assert.match(theme, /CC\.sun = h\.accent/);
  assert.match(theme, /\(AQUA as unknown as string\[\]\)\.splice\(0, 2, h\.gradient\[0\], h\.gradient\[1\]\)/);
});
test('BubbleMoji has no fixed green tick and its green bodies follow Skyline', () => {
  assert.doesNotMatch(moji, /stroke="#00B39B"/);
  assert.match(moji, /GREEN_PALS\.has\(d\.pal\) && sky/); assert.match(theme, /setMojiSky\(\{ solid: h\.accent/);
});
