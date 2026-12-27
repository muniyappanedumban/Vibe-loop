import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sentence } from '../src/lib/sentence.ts';

test('a heading in capitals becomes a sentence, names keep their letters', () => {
  assert.equal(sentence('MAKE A SKILL IN ONE LINE'), 'Make a skill in one line');
  assert.equal(sentence('RAJI ON THIS PHONE'), 'RAJI on this phone');
  assert.equal(sentence('ONLY LOOPVIB SHOPS, NO WEB'), 'Only LoopVib shops, no web');
});
test('other scripts, mixed words and small marks stay as they are', () => {
  for (const s of ['என் மொழி', 'എന്റെ ഭാഷ', 'My skills', ' · ', '']) assert.equal(sentence(s), s);
});
test('with the look off a RAJI page draws the lines it always drew', () => {
  const kit = readFileSync(new URL('../src/screens/rjiKit.tsx', import.meta.url), 'utf8');
  assert.match(kit, /if \(!loop\) return <Text style=\{\[T\.tiny, \{ color: soft \}, style\]\}>/);
  assert.match(kit, /if \(!useSwitch\('loopLook'\)\) return plain;/);
});
