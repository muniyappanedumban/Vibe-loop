// Release gate LV-G15 (owner's checklist, 28 Dec): every list of the make-and-post and chat-thread lane says what it is doing:
// waiting, nothing there, or failed with a way to try again. One line per list; a list that loses its line turns this red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f: string) => readFileSync(f, 'utf8');

test('comments: waiting, offline, failed with retry, and empty are one LoadState', () => {
  const s = read('src/screens/Micro.tsx');
  assert.match(s, /<LoadState offline=\{phase === 'offline'\} loading=\{phase === 'loading' && !items\.length\} err=\{phase === 'err' \? loadErr : null\} onRetry=\{\(\) => reload\(\)\} empty=\{!items\.length \?/);
});

test('trip story: making, nothing to make it from, and failed with retry', () => {
  const s = read('src/screens/TripStory.tsx');
  assert.match(s, /no \? <LoadError msg=\{no\} onRetry=\{\(\) => load\(\)\} \/>/);
  assert.match(s, /busy \? \$t\('app\.screens\.TripStory\.making'/); assert.match(s, /\$t\('app\.screens\.TripStory\.none'/);
});

test('a chat thread: loading while its last message is known, else the empty line', () => {
  const s = read('src/chat/screens/Chats.tsx');
  assert.match(s, /!msgs\.length && c\.last && olderLeft === undefined \? \(netOn \? <Text[^>]*>\{\$t\("app\.chat\.screens\.Chats\.loading"/);
  assert.match(s, /!msgs\.length \? <Text[^>]*>\{\$t\("app\.chat\.screens\.Chats\.no_messages_yet_say_hi"/);
});

test('an old chat: not on this device, reading, and an empty one has a line of its own outside the turned list', () => {
  const s = read('src/chat/screens/OldChats.tsx');
  assert.match(s, /\$t\(K \+ 'missing'/); assert.match(s, /\$t\(K \+ 'reading'/);
  const at = s.indexOf("$t(K + 'none'"), list = s.indexOf('<FlatList inverted');
  assert.ok(at > 0 && at < list, 'the empty line stands before the list, not inside it (a turned list shows its empty part upside down)');
  assert.match(s, /\{!rows\.length \? <Text/);
});
