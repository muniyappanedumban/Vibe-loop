// The ring of faces in a group's talk room (voiceRooms, OFF): R-talk, 27 Dec.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { RING_H, RING_MAX, ringAt } from '../src/lib/friendRules';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('nobody sits on somebody else, on the microphone or outside the ring', () => {
  for (let n = 1; n <= RING_MAX; n++) { const size = n > 6 ? 40 : 50, p = Array.from({ length: n }, (_, i) => ringAt(i, n));
    p.forEach((a, i) => { assert.ok(a.x - 30 >= 0 && a.x + 30 <= 220, `${n}: across`); assert.ok(a.y - size / 2 >= 0 && a.y + size / 2 + 8 <= RING_H, `${n}: down`); assert.ok(Math.hypot(a.x - 110, a.y - 104) >= size / 2 + 26, `${n}: middle`);
      p.slice(i + 1).forEach(b => assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= size, `${n}: apart`)); }); }
});
test('the server says it is a talk room; it is entered with a closed microphone, which the others are told', () => {
  const g = src('chat/screens/GroupCall.tsx'); assert.match(g, /setTalkRoom\(ev\.room === true\)/); assert.match(g, /ev\.room === true && !mutedRef\.current\) \{[^}]*\n?[^}]*enabled = false[\s\S]{0,120}setMuted\(true\); tell\(\{ muted: true \}\)/); assert.match(g, /^(?!.*\/\/.*setFeel).*if \(ev\.feel\) setFeel\(ev\.feel\);/m, 'how the call feels is still taken over'); assert.match(g, /\(roomOn \|\| ringOn\) && !onSfu/); assert.match(g, /<RoomStage ring=\{ringOn\} /, 'a talk room is a ring, also where the audio room look is on');
});
test('less motion, words for a screen reader, the host, and no made-up face', () => {
  const r = src('components/engines/RoomStage.tsx'), f = src('chat/RoomFaces.tsx'); assert.match(r, /setValue\(still \? 0\.4 : l\)/); assert.match(r, /p\.host \? `, \$\{\$t\(K \+ 'host'/); assert.match(r, /!ring && roomTurns === 'Take turns'/);
  assert.match(f, /accessibilityLabel=/); assert.match(f, /uri=\{p\.avatar\}/); assert.ok(!/PEOPLE|require\(/.test(f));
});
