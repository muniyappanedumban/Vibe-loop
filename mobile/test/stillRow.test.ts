import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sameOn } from '../src/lib/nearScreen.ts';

test('a row is drawn again only when one of its things is another one', () => {
  const m = { id: 'a' }; assert.equal(sameOn([m, 'x', 0, NaN], [m, 'x', 0, NaN]), true);
  assert.equal(sameOn([m, 'x'], [{ id: 'a' }, 'x']), false); assert.equal(sameOn([m], [m, 1]), false); assert.equal(sameOn([m, undefined], [m, null]), false);
});
// A message row keeps its picture while the room is drawn again. If its drawing used something that is not in `rowOn`, it would go on showing the old one.
test('the message row of a chat uses nothing that is missing in rowOn', () => {
  const src = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
  const at = src.indexOf('function ChatRoomScreen('); assert.ok(at > 0); const room = src.slice(at, src.indexOf('\n}\n', at));
  const from = room.indexOf('draw={() => <>'); const to = room.indexOf('</>} />)}', from); assert.ok(from > 0 && to > from);
  const row = room.slice(from, to); const a = room.indexOf('const roomLook = '); const on = room.slice(a, room.indexOf('  return (', a)); assert.ok(a > 0 && on.includes('const rowOn ='));
  const made = new Set<string>(['route']);
  for (const x of room.matchAll(/const (\w+)(?::[^=]+)? = /g)) made.add(x[1]);
  for (const x of room.matchAll(/const \[(\w+)(?:, (\w+))?\]/g)) { made.add(x[1]); if (x[2]) made.add(x[2]); }
  for (const x of room.matchAll(/(?:const|,) \{ ([^}=]+) \} = /g)) x[1].split(',').forEach(w => made.add(w.split(':').pop()!.trim()));
  for (const x of room.matchAll(/, (\w+) = (?:use\w+\(|!|\()/g)) made.add(x[1]);
  // the same for as long as the room is open: setters, refs, and functions that read nothing of the room but these
  const still = new Set(['near', 'act', 'run', 'show', 'viewer', 'pick', 'taps', 'scroll', 'goTo', 'unreadLine']);
  // made inside the row's own drawing
  for (const x of row.matchAll(/const (\w+) = |\((\w+)(?:\?)?(?:: [^)=]+)?\) =>|(\w+) =>/g)) { const w = x[1] ?? x[2] ?? x[3]; if (w) still.add(w); }
  const has = (w: string, t: string) => new RegExp(`(?<![\\w.$'"/-])${w}(?![\\w'":-]|=[^=>])`).test(t);
  const old = [...made].filter(w => !still.has(w) && !/^set[A-Z]/.test(w) && has(w, row.replace(/\$t\((['"]).*?\1, /g, '')) && !has(w, on));
  assert.deepEqual(old, [], `in the row but not in rowOn: ${old.join(', ')}`);
  assert.ok(['sel', 'theme', 'toApp'].every(w => made.has(w) && has(w, row)), 'the check sees the names it should');
});
