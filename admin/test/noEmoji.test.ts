// R135 §1 (owner): no emojis in the admin; icons come from the one library admin already has (src/icons.tsx).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const EMOJI = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B50}\u{2B06}\u{2194}-\u{21FF}\u{2328}\u{23CF}\u{23E9}-\u{23FA}\u{FE0F}]/u;
const files = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? files(p) : /\.tsx?$/.test(p) ? [p] : []; });

test('R135: no emoji or pictograph code points anywhere in admin/src', () => {
  const bad = files('src').flatMap(f => readFileSync(f, 'utf8').split('\n').map((l, i) => [f, i + 1, l] as const).filter(([, , l]) => EMOJI.test(l)).map(([f, i]) => `${f}:${i}`));
  assert.deepEqual(bad, []);
});
