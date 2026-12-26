// R135 §1: no emojis in the app; icons come from components/Icon (our own vector set, no new download).
// Ratchet: a file may only lose emojis. A new file, or a count that goes up, fails. Lower a baseline number when you remove some.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const ROOT = new URL('../src/', import.meta.url).pathname;
const EMOJI = /\p{Extended_Pictographic}|\p{Regional_Indicator}/gu;   // flags are made of two regional letters
const base: Record<string, number> = JSON.parse(__RFS(new URL('./noEmojiBaseline.json', import.meta.url), 'utf8'));
// data/standardEmoji.json stands in the baseline with its full number: it IS the list of standard emoji a person can choose in a chat (owner, 26 Dec: chat mood set, OFF), not a picture used by a screen.
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : /\.(tsx?|json)$/.test(f) ? [p] : []; });
const counts = Object.fromEntries(walk(ROOT).map(p => [p.slice(ROOT.length), (__RFS(p, 'utf8').match(EMOJI) ?? []).length]).filter(([, n]) => n));
test('no file gains an emoji, and no new file has one', () => {
  const worse = Object.entries(counts).filter(([f, n]) => n > (base[f] ?? 0)).map(([f, n]) => `${f}: ${n} (allowed ${base[f] ?? 0})`);
  assert.deepEqual(worse, []);
});
test('the baseline only shrinks: a file that is now cleaner must lower its number', () => {
  const stale = Object.entries(base).filter(([f, n]) => (counts[f] ?? 0) < n).map(([f, n]) => `${f}: ${counts[f] ?? 0} now, baseline ${n}`);
  assert.deepEqual(stale, []);
});
test('the detector sees emojis and leaves plain text alone', () => {
  assert.equal(('🎉 ok ✨'.match(EMOJI) ?? []).length, 2); assert.equal(('🇮🇳'.match(EMOJI) ?? []).length, 2); assert.equal(('Chess ♛ a→b ✓'.match(EMOJI) ?? []).length, 0);
});
