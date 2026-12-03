import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { lostAnswer, tookCaptions } from '../src/lib/captionPoll.ts';
const mine = [{ text: 'typed', at: '3' }], job = (status: string, ...t: string[]) => ({ status, captions: t.map(text => ({ text, at: 0 })) });
test('asked again while the person types: their lines stay', () => { for (const st of ['queued', 'running']) assert.deepEqual(tookCaptions(mine, true, job(st)), { rows: mine, made: null }); });
test('the captions come after they typed: offered, not put in their place', () => assert.deepEqual(tookCaptions(mine, true, job('done', 'heard')), { rows: mine, made: [{ text: 'heard', at: '0' }] }));
test('nothing typed: the captions are shown', () => assert.deepEqual(tookCaptions([], false, job('done', 'heard')), { rows: [{ text: 'heard', at: '0' }], made: null }));
test('a lost answer: the card stays and is asked for again (a new object sets off the next try); nothing shown yet stays nothing', () => { const d = job('running'); const x = lostAnswer(d); assert.deepEqual(x, d); assert.notEqual(x, d); assert.equal(lostAnswer(null), null); });
test('the card uses it: every change of a line counts as typed, and no answer clears the card', () => {
  const s = readFileSync(new URL('../src/screens/PostMedia.tsx', import.meta.url), 'utf8'); const i = s.indexOf('function CaptionsCard'); const c = s.slice(i, s.indexOf('\n}\n', i));
  assert.match(c, /catch\(\(\) => setD\(lostAnswer\)\)/); assert.equal((c.match(/(onChangeText=\{v|onPress=\{\(\)) => setRows\(x/g) ?? []).length, 0); assert.ok((c.match(/edit\(x =>/g) ?? []).length >= 4);
});
