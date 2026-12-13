import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { questionProblem, rjiShown, shownAnswer, sourceLine, starters } from '../src/entRjiRules.ts';

test('the section shows only when the panel lists it', () => {
  assert.equal(rjiShown(['dashboard', 'rji']), true); assert.equal(rjiShown(['dashboard']), false); assert.equal(rjiShown(null), false); assert.equal(rjiShown(undefined), false);
});
test('only the topics the role may see are offered', () => {
  assert.deepEqual(starters(['status', 'role']), ['What is our company status?', 'What is my role?']); assert.deepEqual(starters(['unknown']), []);
});
test('a question is 2 to 500 characters', () => {
  assert.ok(questionProblem(' a ')); assert.ok(questionProblem('x'.repeat(501))); assert.equal(questionProblem('How many branches?'), null);
});
test('every kind of reply has words and says where it came from', () => {
  assert.deepEqual(shownAnswer({ kind: 'data', topic: 'branches', answer: '84 branches: 80 open, 4 closed.', sources: [], automated: true }), { text: '84 branches: 80 open, 4 closed.', from: "From your company's own figures", sources: [] });
  const h = shownAnswer({ kind: 'help', answer: 'Prepare a CSV file.', sources: [{ slug: 'ent-bulk-branches', title: 'Add many branches from a file' }], automated: true });
  assert.equal(h.from, 'From the Enterprise help pages'); assert.equal(h.sources[0].title, 'Add many branches from a file');
  assert.equal(shownAnswer({ kind: 'none', answer: null, say: 'I have no help page on that yet.', sources: [], contact: true, automated: true }).text, 'I have no help page on that yet.');
  assert.equal(shownAnswer({ kind: 'refused', answer: "Your role can't see that.", automated: true }).from, 'Not shown for your role');
});
test('the source line never promises help pages that are off, and says no model writes the answers', () => {
  const on = sourceLine({ on: true, helpPages: 7, topics: [], automated: true, note: '' }); const off = sourceLine({ on: true, helpPages: 0, topics: [], automated: true, note: '' });
  assert.match(on, /7 Enterprise help pages/); assert.match(off, /not turned on/); for (const s of [on, off]) assert.match(s, /No AI model writes them/);
});
test('the screen marks every reply as automated and calls only the two routes', () => {
  const src = readFileSync(new URL('../src/entRji.tsx', import.meta.url), 'utf8');
  assert.match(src, /Automated answer/); assert.deepEqual([...src.matchAll(/'(\/ent\/[a-z/]+)'/g)].map(m => m[1]), ['/ent/rji', '/ent/rji/ask']);
  assert.match(src, /if \(!info\.data\?\.on\) return null/);
});
