// R23: Sealed v3 (Megolm) wired into Hush chats, OFF unless the admin turns `sealed` on (+ `sealedGroups` for groups) and the engine runs.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const chats = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'), uc = readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8');
test('the switch: sealed === true, sealedGroups === true for groups, a sealed conversation, and an engine that runs here', () => {
  assert.match(chats, /x\.cfg\.features\.sealed === true/); assert.match(chats, /\(x\.cfg\.features as any\)\.sealedGroups === true/);
  assert.match(chats, /const v3 = !!\(sealedOn && c\?\.e2ee && \(!c\?\.group \|\| sealedGroupsOn\) && sealedSupported\(\)\);/);
});
test('sending: never plain text in a sealed chat; a new device stops the send and shows Approve / Block', () => {
  assert.match(chats, /if \(v3\) \{ if \(!v3Ready\) throw new Error/); assert.match(chats, /await chat\.sendOrKeep\(id, text, meta, \(\) => chat\.sendSealed\(id, text, meta\)\)/);
  assert.match(chats, /if \(e instanceof NewDeviceError\) \{ setNewDevs\(e\.devices\); throw new Error\(e\.message\); \}/);
  assert.match(chats, /decideDevice\(d\.userId, d\.deviceId, true\)/); assert.match(chats, /decideDevice\(d\.userId, d\.deviceId, false\)/);
  assert.match(uc, /const enc = await S\.sealToConv\(convId, me, text\); await wrap\(once\(sendKey\(convId, \{ text, replyTo: meta\.replyTo, sealed: 3 \}\), id => call\('POST', `\/conv\/\$\{convId\}\/messages`, \{ id: sendId \?\? id, kind: 'text', sealed: enc, \.\.\.meta \}\)/);
});
test('receiving: v3 messages open through the engine (1:1 and groups); unopened ones say so; an unchecked sender device is marked', () => {
  assert.match(uc, /if \(\(m\.enc as any\)\?\.v === 3\)/); assert.match(uc, /S\.sealedReadyFor\(me\) \? await S\.openMessageInfo\(/); assert.match(uc, /out\[m\.id\] = r\?\.text \?\? CANT_OPEN; if \(r\?\.unverified\) unv\[m\.id\] = true;/);
  assert.match(chats, /msg\.unverified \? <Text[^>]*>\{unverifiedSenderNote\(/);
});

test('groups: device changes since last look are shown as lines (stored per account + chat), only for sealed groups', () => {
  assert.match(chats, /if \(!v3 \|\| !v3Ready \|\| !c\?\.group\) \{ setDevLines\(\[\]\); return; \}/);
  assert.match(chats, /const key = `vl-sealed-devs-\$\{me\}-\$\{id\}`;/); assert.match(chats, /groupDeviceLines\(before, now,/);
  assert.match(chats, /devLines\.map\(\(l, k\) => <Text key=\{`dl\$\{k\}`\} accessibilityRole="alert"/);
});
