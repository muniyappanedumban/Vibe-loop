import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { trimOf, correct, nextLook } from '../src/lib/trim.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
/** A 60 s clip played for `secs`, as VideoClip drives it. Returns every source second that was on screen. */
function play(e: any, secs: number, speed = 1) {
  const tr = trimOf(e); let t = 0, look = 0, seen: number[] = [];
  for (let ms = 0; ms < secs * 1000; ms += 10) {
    if (ms >= look) { const c = correct(tr, t); if (c != null) t = c; look = ms + nextLook(tr, t, speed); }
    seen.push(t); t += 0.01 * speed; if (t >= 60) t = tr ? tr.a : 0;
  }
  return seen;
}
test('start cut, end left at full length: the cut part never comes back on later loops (it did, every loop)', () => {
  const s = play({ trimStart: 20, trimEnd: 60 }, 130); assert.ok(Math.min(...s) >= 20); assert.ok(s.filter(x => x < 20.5).length > 100);   // it really looped
});
test('both ends cut, at every speed: nothing outside, within one frame', () => {
  for (const sp of [0.5, 1, 1.5, 2]) { const s = play({ trimStart: 10, trimEnd: 12.37 }, 30, sp); assert.ok(Math.min(...s) >= 10); assert.ok(Math.max(...s) <= 12.37 + 0.04, `${sp} ${Math.max(...s)}`); }
});
test('only the end cut; not trimmed; nonsense values', () => {
  assert.ok(Math.max(...play({ trimStart: 0, trimEnd: 5 }, 20)) <= 5.04);
  for (const e of [null, undefined, {}, { trimStart: 0, trimEnd: 0 }, { trimStart: NaN, trimEnd: -3 }, { trimStart: Infinity }]) assert.equal(trimOf(e as any), null);
  assert.deepEqual(trimOf({ trimStart: 20, trimEnd: 10 }), { a: 20, b: 0 });
  assert.equal(correct(null, 99), null); assert.equal(correct({ a: 5, b: 9 }, NaN), null); assert.equal(correct({ a: 5, b: 9 }, 4.8), null); assert.equal(correct({ a: 5, b: 9 }, 4.7), 5); assert.equal(correct({ a: 5, b: 9 }, 9), 5);
  assert.equal(nextLook(null, 1), 200); assert.equal(Math.round(nextLook({ a: 0, b: 5 }, 4.9, 2)), 50); assert.equal(nextLook({ a: 0, b: 5 }, 4.999), 16); assert.equal(nextLook({ a: 0, b: 5 }, 7), 200);
});
test('both players use it: no native loop while trimmed, and the end of the file restarts at the trim', () => {
  for (const f of ['../src/components/VideoClip.tsx', '../src/chat/media.tsx']) { const s = __RFS(new URL(f, import.meta.url), 'utf8');
    assert.match(s, /loop = !tr/, f); assert.match(s, /'playToEnd'/, f); assert.match(s, /correct\(tr,/, f); assert.match(s, /nextLook\(tr,/, f); }
});
