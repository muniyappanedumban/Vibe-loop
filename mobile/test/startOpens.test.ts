import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = readFileSync(new URL('../index.ts', import.meta.url), 'utf8');
test('the app opens also when the saved look cannot be put on', () => {
  const end = src.slice(src.lastIndexOf('.catch(')), line = end.slice(0, end.indexOf('\n'));
  assert.match(line, /report\(e, false, 'start'\)/); assert.match(line, /if \(!opened\) open\(\)/);
  assert.ok(src.indexOf('dress(); rebuildSheets()') < src.indexOf(' open();'), 'the look comes before the first screen');
  assert.equal(src.split("require('./App').default").length, 2);
});
