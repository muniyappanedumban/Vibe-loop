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
