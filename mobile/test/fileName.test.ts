// 26 Dec, seen on the phone: "Biggest files: 98641.mp4, c7328a1c-ab54-4ae0-818d-5e564339fb25.jpeg, file", "0.0 MB", and chats of the vault by name.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { fileKind, saysNothing } from '../src/lib/fileName'; import { sizeText } from '../src/lib/moreParts';
test('a name that says nothing is known, a real name stays', () => {
  for (const n of ['98641.mp4', '100171.jpg', 'c7328a1c-ab54-4ae0-818d-5e564339fb25.jpeg', 'c7328a1cab544ae0818d5e564339fb25', 'file', 'Video', '', null, '2026-12-24 10.11.mp4']) assert.equal(saysNothing(n), true, String(n));
  for (const n of ['Aadhaar.pdf', 'IMG_2034.jpg', 'invoice 12.pdf', 'Amma birthday.mp4', 'பாடல்.mp3', 'facade.png']) assert.equal(saysNothing(n), false, n);
});
test('its kind is said: from the message, else from the end of the name', () => {
  assert.deepEqual([fileKind('image'), fileKind('video'), fileKind('voice'), fileKind('file', 'a.pdf'), fileKind(null, '98641.mp4'), fileKind(undefined, 'x.jpeg'), fileKind(null, 'x'), fileKind('file', 'clip.mp4')], ['photo', 'video', 'voice', 'file', 'video', 'photo', 'file', 'file']);
});
test('a small file has its size in KB, never "0.0 MB"', () => { assert.equal(sizeText(1), '1 KB'); assert.equal(sizeText(40_000), '39 KB'); assert.equal(sizeText(35_231_744), '33.6 MB'); });
test('Storage & data never names a chat of the vault', () => {
  const s = readFileSync(new URL('../src/chat/screens/HushSettings.tsx', import.meta.url), 'utf8'), at = s.indexOf('function StorageBreakdown'); const page = s.slice(at, s.indexOf('\n}\n', at));
  assert.match(page, /d\.byChat\.filter\(r => shown\(r\.convId\)\)/); assert.match(page, /d\.largest\.filter\(f => shown\(f\.convId\)\)/); assert.equal((page.match(/d\.byChat/g) ?? []).length, 1);
});
