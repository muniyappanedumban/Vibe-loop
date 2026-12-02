// Audit-A H8 silent message: OFF unless features.silentMessages === true; sends `silent: true` once, never with urgent.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
test('the switch is read strictly and the chip shows only when it is on', () => {
  assert.match(s, /f\.silentMessages === true && f\[`\$\{sec\}\.silentMessages`\] === true/); assert.match(s, /!sealed && silentOn \? <CChip icon="mute"/);
});
test('silent goes on the next message only, and never together with urgent (server 400)', () => {
  assert.match(s, /const q = silentOn && silentNext && !u; setUrgentNext\(false\); setSilentNext\(false\);/);
  assert.match(s, /\.\.\.\(q \? \{ silent: true \} : \{\}\)/);
  assert.match(s, /if \(!silentNext\) \{ setUrgentNext\(false\);/);
});
test('a silent message carries a quiet 🔕 mark', () => { assert.match(s, /msg\.silent \? <Text/); });
test('any send of mine clears the choice, so it never jumps to a later text', () => { assert.match(s, /useEffect\(\(\) => \{ setSilentNext\(false\); \}, \[myNewest\]\)/); });
