import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { ownTotals } from '../src/lib/ownTotals';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('the Growth page shows only the person’s own numbers, never a sample', () => {
  const s = __RFS(new URL('../src/screens/Extras.tsx', import.meta.url), 'utf8'); const a = s.indexOf('export function Growth()'), g = s.slice(a, s.indexOf('function PostDefaults', a));
  assert.ok(a > 0 && g.length > 1000); assert.doesNotMatch(g, /sample/i); assert.doesNotMatch(g, /NotReady/); assert.doesNotMatch(g, /const hours = \[/);
  assert.match(g, /\/me\/creator\/analytics/); assert.match(g, /ownTotals\(st\.posts\.filter\(p => p\.mine\)\)/); assert.match(g, /\/me\/best-times/);
});
test('totals of the posts on this phone', () => {
  const p = (id: string, views: number, shares: number) => ({ id, text: id, views, shares, reactions: { heart: 2 }, comments: [1] });
  const r = ownTotals([p('a', 10, 0), p('b', 10, 4)]); assert.equal(r.totals.engagementRate, 0.5); assert.equal(r.topPosts[0].id, 'b');
  assert.equal(ownTotals([]).totals.engagementRate, null); assert.equal(ownTotals([]).totals.posts, 0);
});
