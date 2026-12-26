// Conform check 13 Dec (vibeloop9's Hush chat rows): no teal quote box, the time is not under a reaction, the glass room has no flat block.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const s = __RFS(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
test('the quoted reply takes the Skyline accent, not teal', () => assert.ok(s.includes('s.quote, skyC && { borderLeftColor: skyC.accent, backgroundColor: skyC.surface2 }')));
test('a reaction sits left and the time keeps room above it', () => { assert.ok(s.includes('v2 || !me ? { left: 8 } : { right: 8 }')); assert.ok(s.includes('marginBottom: msg.reactions.length ? 8 : 0')); });
test('in glass the composer and their bubbles are glass, and the ground shows through', () => {
  assert.ok(s.includes("roomGlass && { backgroundColor: 'transparent' }") && s.includes('roomGlass.glass!.fillStrong') && s.includes('skyGl.fillStrong'));
});
test('the encryption line and the times use the mode\'s soft ink', () => { assert.ok(s.includes('skySt && { color: skySt.c.inkSoft }')); assert.ok(s.includes('skyC?.inkSoft ?? CC.inkSoft')); });
test('phone recheck 13 Dec: the time under a bubble clears the reaction; dark keeps readable words on the gradient', () => {
  assert.ok(s.includes('marginTop: Object.keys(reacts).length ? 18 : 2') && s.includes("skyG && isDark('chat') ? DEEP_SENT"));
  const ui = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'); assert.ok(ui.includes("kind === 'prism' ? mainOf(sky.c).ink"));
});
