// The live-location bar lies over every page while a person shares: every kind of header leaves room for it, so it never covers a title, a search box or the first message.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { setBarRoom, useBarRoom } from '../src/lib/barRoom.ts';
const src = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
test('no bar, no room; the height is a whole number and never below 0', () => { assert.equal(useBarRoom.getState().h, 0); setBarRoom(94.4); assert.equal(useBarRoom.getState().h, 94); setBarRoom(-3); assert.equal(useBarRoom.getState().h, 0); });
test('the header of the pages, of the chats and of one chat make the room', () => {
  assert.match(src('components/UI.tsx'), /<PageHeader \{\.\.\.p\} \/>\{room \?/); assert.equal(src('chat/night/LoopHead.tsx').split('{gap}').length - 1, 2); assert.equal(src('chat/ui.tsx').split('<BarGap />').length - 1, 2);
  assert.ok(+src('chat/LiveLocation.tsx').match(/layout\.height \+ (\d+)/)![1] >= +src('chat/LiveLocation.tsx').match(/top: top \+ (\d+)/)![1] - 62);
});
