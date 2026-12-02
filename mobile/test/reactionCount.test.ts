import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { oneCount, reactionText, reactionTotal, reactionsShown } from '../src/lib/reactionCount.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const f = (n: number) => `#${n}`;
test('shown: the sum', () => { const p = { reactions: { heart: 2, m5: 3 } }; assert.equal(reactionTotal(p), 5); assert.equal(reactionText(p, f), '#5'); assert.equal(oneCount(p, 'heart'), '2'); assert.equal(oneCount(p, 'fire'), '0'); });
test('hidden: nothing, also after the own tap was added', () => { const p = { reactionsHidden: true, reactions: { heart: 1 } }; assert.equal(reactionsShown(p), false); assert.equal(reactionTotal(p), null); assert.equal(reactionText(p, f), ''); assert.equal(oneCount(p, 'heart'), ''); });
test('an older server says nothing: shown as before', () => assert.equal(reactionText({ reactions: { heart: 1 } }, f), '#1'));
test('a real zero is shown', () => assert.equal(reactionText({ reactions: {} }, f), '#0'));
test('no reactions at all in the answer', () => assert.equal(reactionTotal({ reactions: null }), 0));
test('the feed has no sum of its own left beside a post', () => {
  const s = __RFS(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.ok(!s.includes("hideLikes && p.by === 'me'")); assert.ok(!s.includes('n: compact(Object.values(p.reactions)')); assert.ok(!s.includes('{p.reactions[r.key] ?? 0}'));
});
