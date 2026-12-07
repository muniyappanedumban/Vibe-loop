import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const r = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
test('P11: the safety section is strictly OFF, asks before it acts, and goes through the one block path', () => {
  const s = r('src/chat/ChatSafety.tsx'); assert.match(s, /chatSafety === true/); assert.doesNotMatch(s, /'\/block|setEdge/); assert.match(s, /block\(peer!, true\)/); assert.match(s, /blockAndReport\(/);
  assert.doesNotMatch(s, /onPress=\{\(\) => (go|run)\('(block|leave)/); assert.match(r('src/chat/screens/Chats.tsx'), /\{safetyOn && hasSafety\(c\) \? <CollapsibleSection/);
  assert.match(r('../backend/app/config_resolver.py'), /setdefault\("chatSafety", False\)/);
});
test('P11: "left" or "blocked" is said only to the account that asked', () => { const s = r('src/chat/ChatSafety.tsx'); assert.match(s, /if \(same\(mine\)\) \{ show\(r\.words/); assert.match(s, /if \(!same\(mine\)\) return; setSent\(s\)/); assert.match(s, /w => \{ if \(same\(mine\)\) show\(w, true\)/); });
test('P07: a decision opens its own message, and a message that is not loaded opens the chat as always', () => {
  const s = r('src/chat/screens/Chats.tsx'); assert.match(s, /navigate\('ChatRoom', \{ id, at: m\.id, tap: Date\.now\(\) \}\)/); assert.match(s, /tap !== tapSeen\.current && msgs\.length\).*msgs\.some\(m => m\.id === route\.params\.at\)/);
  assert.match(s, /last\?\.from === 'me' && !goTo\.current/);
});
