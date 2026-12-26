import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { addNew, atEnd } from '../src/lib/liveTalk';
const src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('a comment is never there twice, also when two answers brought it, and only the newest stay', () => {
  const a = [{ id: 1 }, { id: 2 }]; assert.deepEqual(addNew(a, [{ id: 2 }, { id: 3 }, { id: 3 }]), [{ id: 1 }, { id: 2 }, { id: 3 }]); assert.deepEqual(addNew(a, []), a);
  assert.deepEqual(addNew(a, [{ id: 3 }, { id: 4 }], 3), [{ id: 2 }, { id: 3 }, { id: 4 }]);
});
test('the list goes on by itself only while the newest comment is in view', () => {
  const at = (y: number) => atEnd({ contentOffset: { y }, layoutMeasurement: { height: 200 }, contentSize: { height: 1000 } });
  assert.equal(at(800), true); assert.equal(at(770), true); assert.equal(at(400), false); assert.equal(atEnd({ contentOffset: { y: 0 }, layoutMeasurement: { height: 200 }, contentSize: { height: 60 } }), true);
});
test('a live: one look at the comments at a time, my own words at once, Try again when joining failed, and End asks first', () => {
  const s = src('screens/LiveRoom.tsx');
  assert.match(s, /if \(asking\.current\) return; asking\.current = true/); assert.match(s, /finally\(\(\) => \{ asking\.current = false; \}\)/); assert.match(s, /\{ text: t \}\)\.then\(look\)/);
  assert.match(s, /retry \? <Btn small title=\{\$t\('app\.components\.UI\.try_again'/); assert.match(s, /\}, \[id, turn\]\);/); assert.match(s, /const end = async \(\) => \{ if \(!\(await confirm\(/);
  assert.match(s, /sh\) return bad \? <LoadError msg=\{bad\} onRetry=\{load\}/);      // the host always sees why the controls are missing
});
