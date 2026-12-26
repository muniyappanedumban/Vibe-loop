import { test } from 'node:test'; import assert from 'node:assert/strict'; import { storyRows, storyText } from '../src/storyRows';
test('creator stories go to lines and back, also while somebody is still typing', () => {
  const rows: [string, string][] = [['Riya', 'I post my drawings here. '], ['', ''], ['Arjun', 'My shop\nsince 2019 | open']]; const t = storyText(rows); assert.equal(t.split('\n').length, 3); const back = storyRows(t);
  assert.deepEqual(back, [['Riya', 'I post my drawings here. '], ['', ''], ['Arjun', 'My shop since 2019 / open']]); assert.equal(storyText(back), t); assert.deepEqual(storyRows(undefined), []); assert.deepEqual(storyRows(''), []); assert.deepEqual(storyRows('No line here'), [['No line here', '']]);
});
