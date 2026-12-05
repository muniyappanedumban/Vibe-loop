// R125 one-tap automatic edit, app part: "Edit for me" shows only with features.autoEditOneTap === true, and the server's plan goes into the
// timeline through addSuggested, so it is one step that Undo takes out whole.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/components/TimelineSync.tsx', import.meta.url), 'utf8');
test('the button is OFF unless the admin switch is on', () => {
  assert.match(src, /features as any\)\.autoEditOneTap === true/); assert.match(src, /\{oneTapOn \? <Btn small title=\{\$t\("app\.components\.TimelineSync\.edit_for_me"/);
});
test('the plan, not the raw lists, is used for the one-tap kind, and it goes in as one undo step', async () => {
  assert.match(src, /const plan = kind === 'auto' \? r\.plan : null;/); assert.match(src, /addSuggested\(latest\.current, \(plan \?\? r\)\.cuts \?\? \[\], \(plan \?\? r\)\.splits \?\? \[\]\)/);
  const { hNew, addSuggested, undo } = await import('../src/lib/timeline.ts');
  const h0 = hNew(20); const a = addSuggested(h0, [{ at: 2, until: 4 }], [5, 9]);   // a plan's cuts and on-beat splits
  assert.equal(a.n, 4); assert.deepEqual(undo(a.h).now, h0.now);
});
test('look suggestions: OFF unless autoLook; only our own looks are shown; taking one is the post edit with the lens', () => {
  assert.match(src, /features as any\)\.autoLook === true/); assert.match(src, /\{lookOn \? <Btn small kind="ghost" title=\{\$t\("app\.components\.TimelineSync\.suggest_look"/);
  assert.match(src, /filter\(\(l: Look\) => LENSES\.some\(x => x\.key === l\.lens\)\)/); assert.match(src, /call\('PATCH', path, \{ lens: l\.lens \}\)/);
  assert.doesNotMatch(src, /fix(es)? (the|your) (video|clip)/i);   // a look suits a clip; it repairs nothing
});
test('dubbing: OFF unless autoDub, made by a machine and said so, and the caption notice only when the server counts lines', () => {
  const d = readFileSync(new URL('../src/components/DubPanel.tsx', import.meta.url), 'utf8');
  assert.match(src, /features as any\)\.autoDub === true/); assert.match(src, /\{suggestOn && dubOn \? <DubPanel path=\{path\} \/> : null\}/);
  assert.match(d, /Made by a machine\. Check every line before you use it\./); assert.match(d, /call<Job>\('POST', `\$\{path\}\/dub`, \{ lang \}\)/);
  assert.match(src, /\(srv as any\)\.captionsNotBurned > 0/);
});
test('highlights (L1356/L1355/L1364): OFF unless autoHighlights; a clip is marked by two splits (three scenes), one undo step', async () => {
  assert.match(src, /features as any\)\.autoHighlights === true/); assert.match(src, /\{storyOn \? <Btn small kind="ghost" title=\{\$t\("app\.components\.TimelineSync\.find_highlights"/);
  assert.match(src, /addSuggested\(latest\.current, \[\], \[c\.at, c\.until\]\)/);
  const { hNew, addSuggested, undo } = await import('../src/lib/timeline.ts');
  const h0 = hNew(70); const a = addSuggested(h0, [], [30, 45]); assert.equal(a.n, 3);   // two marks make three scenes; the clip is the middle one assert.deepEqual(undo(a.h).now, h0.now);
});
