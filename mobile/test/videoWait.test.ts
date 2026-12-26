import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ERROR_AFTER, fresh, look, SPIN_AFTER, step } from '../src/lib/videoWait';
const at = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
test('a video that starts at once never shows a loading sign; a slow one does, until its first picture', () => {
  let w = fresh(0); assert.equal(look(w, 100, true), 'none'); assert.equal(look(step(w, 'frame', 200), 5000, true), 'none');
  assert.equal(look(w, SPIN_AFTER, true), 'spin'); assert.equal(look(w, 9999, false), 'none'); w = step(w, 'ready', 600); assert.equal(look(w, 700, true), 'spin'); w = step(w, 'frame', 800); assert.equal(look(w, 9000, true), 'none');
});
test('a stop in the middle shows the sign only when it lasts', () => { let w = step(fresh(0), 'frame', 100); w = step(w, 'loading', 1000); assert.equal(look(w, 1300, true), 'none'); assert.equal(look(w, 1600, true), 'spin'); assert.equal(look(step(w, 'ready', 1700), 9000, true), 'none'); });
test('an error offers Try again after a moment, and trying starts the wait again', () => {
  let w = step(fresh(0), 'error', 100); assert.equal(look(w, 200, true), 'spin'); assert.equal(look(w, 100 + ERROR_AFTER, true), 'error'); w = step(w, 'loading', 2000); assert.equal(look(w, 3000, true), 'error');
  w = step(w, 'again', 3000); assert.equal(look(w, 3100, true), 'none'); assert.equal(look(w, 3600, true), 'spin');
});
test('the Videos page never says "no videos" when the list could not be loaded', () => {
  assert.match(at('screens/Social.tsx'), /<FlickNone [^\n]*state=\{!on \? 'offline' : srv\.failed \? 'failed' : 'none'\} onAgain=\{\(\) => load\(\)\}/);
  const p = at('components/FlickPages.tsx'); for (const x of ["state === 'offline'", "state === 'failed'"]) assert.match(p.slice(p.indexOf(`if (${x})`)).split('\n')[0], /try_again[^\n]*onAgain/);
  assert.ok(p.indexOf("if (state === 'failed')") < p.indexOf('no_videos')); });
test('the clip shows the cover on the Videos page and in the feed', () => { assert.match(at('components/VideoClip.tsx'), /<VideoWait seen=\{wait\.seen\}/); });
