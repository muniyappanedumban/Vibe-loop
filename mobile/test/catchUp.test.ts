// Audit-A G9: the "all caught up" line in Circle, OFF unless the admin turns it on; the person can hide it.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { catchUpIndex, catchUpOn } from '../src/lib/catchUp';
test('the line sits before the first Drop from before the last visit, only when newer Drops are above it', () => {
  assert.equal(catchUpIndex([{ at: 50 }, { at: 40 }, { at: 10 }], 20), 2);
  assert.equal(catchUpIndex([{ at: 10 }, { at: 5 }], 20), -1);    // nothing new: no line at the top
  assert.equal(catchUpIndex([{ at: 50 }, { at: 40 }], 20), -1);   // all new: nothing older loaded yet
  assert.equal(catchUpIndex([{ at: 50 }, { at: 10 }], null), -1); // first visit
  assert.equal(catchUpIndex([{ at: 50 }, {}, { at: 10 }], 20), 2);
});
test('admin switch, and the person can hide it', () => {
  assert.equal(catchUpOn({}, false), false); assert.equal(catchUpOn({ catchUp: true }, false), true); assert.equal(catchUpOn({ catchUp: true }, true), false);
  const s = readFileSync(new URL('../src/screens/Social.tsx', import.meta.url), 'utf8');
  assert.match(s, /feed === 'Circle' && catchUpOn\(/); assert.match(s, /i === cuAt \?/);
});
