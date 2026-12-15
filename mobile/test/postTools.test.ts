// Owner, 15 Dec 2026: the new post page showed no sound, no volume and no filters. They are one row under the picture now.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/screens/Studio.tsx', import.meta.url), 'utf8'), clip = readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8');
test('the tool row stands before the caption and has sound, filters, trim, text and draw', () => {
  const row = src.indexOf("[['sound', hear"), cap = src.indexOf('{captionUp ? captionBox : null}'); assert.ok(row > 0 && row < cap);
  for (const k of ['sound', 'looks', 'video', 'layers', 'draw']) { assert.ok(src.slice(row, cap).includes(`['${k}'`), k); if (k !== 'sound') assert.ok(src.includes(`adv('${k}')`), k); }
});
test('the volume is offered only while the server can put it into the file, and no sound is silent at once', () => {
  assert.match(src, /postVolume === true\) && mode === 'post'/); assert.match(src, /\{volOn \? </); assert.match(clip, /const muted = vol === 0 \|\|/);
});
