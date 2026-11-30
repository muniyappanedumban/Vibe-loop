import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { normTopic, withTopic } from '../src/lib/topics';
test('topic rule matches the server', () => {
  assert.equal(normTopic('#Coffee'), 'coffee'); assert.equal(normTopic('  ##தமிழ் '), 'தமிழ்'); assert.equal(normTopic('a_b1'), 'a_b1'); assert.equal(normTopic('हिन्दी'), 'हिन्दी'); assert.equal(normTopic('cafe\u0301'), 'caf\u00e9');
  for (const bad of ['', '#', 'bad tag', '_x', 'x!', 'a'.repeat(31)]) assert.equal(normTopic(bad), null, bad);
});
test('follow list: newest first, no duplicates, unfollow removes', () => {
  assert.deepEqual(withTopic(['a', 'b'], 'b', true), ['b', 'a']);
  assert.deepEqual(withTopic(['a', 'b'], 'a', false), ['b']);
});
test('Topics tab only when the admin switched topicFollow on, and it reads the offset feed', () => {
  const s = readFileSync('src/screens/Social.tsx', 'utf8');
  assert.match(s, /features\.topicFollow === true/);
  assert.match(s, /v2\.current && feed !== 'Topics'/);
  assert.match(s, /f === 'Topics' \? topicsOn/);
});
