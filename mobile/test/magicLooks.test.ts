// Magic filters (features.magicEdit): the list of looks says when it is coming, when it failed (Try again) and when there is none.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../src/components/MagicEdit.tsx', import.meta.url), 'utf8');
test('the looks have a waiting, a failed and an empty state', () => {
  assert.match(src, /looks === null \? <LoadState loading=\{!looksErr\} err=\{looksErr\} onRetry=\{loadLooks\}/);
  assert.match(src, /looks !== null && !looks\.length \? <Text/);
  assert.doesNotMatch(src, /magic\/filters'\)\.then\([^)]*\)\.catch\(\(\) => \{\}\)/);
});
test('looks by place (placeLooks, OFF): eight kinds of place in the one list, shown only with the switch, never a town the person did not type', () => {
  const p = K.MAGIC.filter(x => x.group === 'place'); assert.equal(p.length, 8); assert.ok(K.GROUPS.includes('place'));
  const pick = src('../src/components/MagicPick.tsx'); assert.match(pick, /placeOn = own && f\.placeLooks === true/); assert.match(pick, /GROUPS\.filter\(x => x !== 'place' \|\| placeOn\)/);
  const l = K.magicLayers(p[0], '', 'Ooty'); assert.ok(l.some(y => y.kind === 'text' && y.tag === 'place' && y.value === 'Ooty') && !l.some(y => y.kind === 'text' && !y.tag));
  assert.ok(!K.magicLayers(p[0], '', null).some(y => y.kind === 'text'), 'no town typed: no town on the photo');
});
