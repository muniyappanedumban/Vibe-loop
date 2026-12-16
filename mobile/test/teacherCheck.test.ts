import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { CHECKS, DOCS, docProblem } from '../src/lib/trust.ts';
const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');
test('a tutor asks with a teaching paper and a photo of it', () => {
  assert.ok(CHECKS.some(c => c.kind === 'teacher')); assert.equal(DOCS.teaching_paper.named, true);
  const d = { kind: 'teaching_paper', number: '', last4: '', fields: { name: 'Riya', school: 'City College' }, files: [] as string[] };
  assert.match(docProblem(d)!, /photo or PDF/); assert.equal(docProblem({ ...d, files: ['a'] }), null);
});
test('the words and the door follow the switch, and nobody is called unchecked', () => {
  const c = src('components/TeacherCheck.tsx'); assert.match(c, /if \(!on \|\| of\.teacherChecked !== true\) return null/); assert.match(c, /if \(!on \|\| !d\) return null/); assert.doesNotMatch(c, /[Uu]nchecked'|[Nn]ot checked/);
  for (const f of ['screens/LoopSessions.tsx', 'screens/LoopPosts.tsx']) { assert.match(src(f), /<CheckedByUs of=/); assert.match(src(f), /<TeacherDoor /); }
});
