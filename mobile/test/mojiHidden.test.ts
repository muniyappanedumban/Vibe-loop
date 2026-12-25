import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { offered } from '../src/lib/mojiHidden.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const all = [1, 2, 3, 4].map(id => ({ id })); const ids = (x: { id: number }[]) => x.map(m => m.id);
test('hidden numbers are not offered; the person’s own pack is kept; nothing or a broken list hides nothing', () => {
  assert.deepEqual(ids(offered(all, [2, 4])), [1, 3]); assert.deepEqual(ids(offered(all, [2, 4], [4])), [1, 3, 4]);
  for (const h of [undefined, null, [], 'x', {}]) assert.deepEqual(ids(offered(all, h)), [1, 2, 3, 4]);
});
test('every place where people choose one uses it; showing one never does', () => {
  const rd = (f: string) => __RFS(new URL('../src/' + f, import.meta.url), 'utf8');
  for (const f of ['components/ReactionSheet.tsx', 'components/SuggestBar.tsx', 'screens/Extras.tsx', 'screens/Connect.tsx', 'screens/Micro.tsx']) { assert.match(rd(f), /offered\(VIBEMOJI, /, f); assert.doesNotMatch(rd(f), /\bVIBEMOJI\.(filter|slice|map)\(/, f); }
  for (const f of ['screens/Social.tsx', 'screens/Extras.tsx']) assert.match(rd(f), /offered\(REACTIONS, /, f);
  assert.doesNotMatch(rd('components/VibeMoji.tsx') + rd('lib/vibemoji.ts'), /mojiHidden|mojiOffer/);
});
