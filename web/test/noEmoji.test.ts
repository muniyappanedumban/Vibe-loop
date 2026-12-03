import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
// R135 §1: no emojis and no symbol glyphs used as icons in web UI source; icons come from src/icons.tsx.
// Typographic → inside sentences is allowed; pictographs, dingbats, menu/sort/check/back glyphs are not.
const BAD = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{2190}\u{2195}\u{21C5}\u{25B2}-\u{25BF}\u{2630}]/u;
function files(d: string): string[] { return readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? files(p) : /\.(tsx|ts|css)$/.test(f) ? [p] : []; }); }
test('web source has no emoji or glyph icons', () => {
  const hits = files(new URL('../src', import.meta.url).pathname).flatMap(p => readFileSync(p, 'utf8').split('\n').map((l, i) => BAD.test(l) ? `${p}:${i + 1}` : '').filter(Boolean));
  assert.deepEqual(hits, []);
});
