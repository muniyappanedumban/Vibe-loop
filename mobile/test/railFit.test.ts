import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { DENSE_GAP, railFit, RAIL_SMALL, TIGHT_GAP } from '../src/lib/railFit';
const page = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
test('the side buttons always fit under the tabs, on small and tall phones and with big letters', () => {
  for (const height of [640, 720, 800, 915, 1000]) for (const n of [5, 6, 7, 8]) for (const fontScale of [1, 1.3, 2]) for (const [btn, gap, pad] of [[50, 18, 0], [50, 22, 0], [48, 16, 0], [48, 10, 24]]) {
    const room = height - (36 + 112) - 188, words = n - 1, numbers = 3, line = 4 + 16 * fontScale; const f = railFit({ n, words, numbers, room, btn, gap, pad, fontScale });
    const tall = f === 'full' ? n * btn + words * line + (n - 1) * gap + pad : f === 'tight' ? n * RAIL_SMALL + numbers * line + (n - 1) * TIGHT_GAP : n * RAIL_SMALL + (n - 1) * DENSE_GAP;
    if (height >= 720 || n < 7) assert.ok(tall <= room, `${height} ${n} ${fontScale} ${f}: ${tall} > ${room}`);
  }
});
test('a tall phone keeps the big buttons with words; a short one never does', () => { const o = { n: 6, words: 5, numbers: 0, room: 579, btn: 50, gap: 18 }; assert.equal(railFit(o), 'full'); assert.equal(railFit({ ...o, short: true }), 'tight'); });
test('the glass panel is as tall as its buttons, and small sizes win over a look', () => {
  const rail = page.match(/<View style=\{\[s\.rail,[^\n]*/)![0]; assert.doesNotMatch(rail, /top:/);
  assert.match(page, /wear && wear\.btn, tight && s\.railBtnS\]/); assert.doesNotMatch(page, /tight && s\.railBtnS, (vlook|wear)/);
});

test('a short phone: only as many buttons as fit, the rest stand in More', async () => { const { railMost } = await import('../src/lib/railFit.ts'); assert.equal(railMost(228), 5); assert.equal(railMost(227), 4);
  const { readFileSync } = await import('node:fs'); const page = readFileSync('src/screens/Social.tsx', 'utf8'), more = readFileSync('src/components/FlickMore.tsx', 'utf8');
  assert.match(page, /<FlickMore [^>]*moved=\{moved\}/); assert.match(more, /moved\?\.map\(/); });

test('a video that did not load: Try again lies above the tap layer of the Videos page', () => {
  const clip = readFileSync(new URL('../src/components/VideoClip.tsx', import.meta.url), 'utf8');
  assert.ok(clip.indexOf('<FlickParts ') > 0 && clip.indexOf('<VideoWait ') > clip.indexOf('<FlickParts ')); });
