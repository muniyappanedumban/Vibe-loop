import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = (f: string) => readFileSync(f, 'utf8'); const e = read('src/chat/EditHistory.tsx'), c = read('src/chat/screens/Chats.tsx');
test('edit history: where a person edits they are told others can see the earlier text, only while the switch is on', () => {
  assert.match(e, /editHistory === true/); assert.match(e, /Others in this chat can see the earlier text\./); assert.match(c, /<EditNotice m=\{editing\} \/>/);
});
test('earlier texts: only for a message that has some; cards and stickers as words; a late or another account\'s answer dropped', () => {
  assert.match(c, /sel\.editCount && !sel\.deleted \?/); assert.match(e, /shortWords\(v\.text\)/); assert.match(e, /live && same\(mine\)/); assert.match(e, /m\.deleted \|\| !a\.versions\.length/);
});
test('"Forwarded" comes only from the server\'s own fields, never on an unsent message', () => {
  assert.match(e, /m\.deleted \|\| !m\.forwarded \? ''/); assert.match(c, /forwardedWords\(msg\) \?/);
});
test('earlier texts can be copied only where messages can (admin\'s chatCopy)', () => {
  assert.match(readFileSync('src/chat/EditHistory.tsx', 'utf8'), /selectable=\{copy\}/); assert.match(readFileSync('src/chat/screens/Chats.tsx', 'utf8'), /<EditHistory m=\{histOf\} copy=\{copyOn\}/);
});
