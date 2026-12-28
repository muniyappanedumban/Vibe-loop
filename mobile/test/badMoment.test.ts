import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const r = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
const page = () => { const s = r('screens/Hub.tsx'); return s.slice(s.indexOf('export function SpeakUp'), s.indexOf('export function CreatorProfile')); };
test('Speak Up: what the team wrote is shown, not only the state', () => { const s = page(); assert.match(s, /t\.updates\[t\.updates\.length - 1\]\.message/); assert.doesNotMatch(s, /t\.note\b/); });
test('Speak Up urgent: two words are enough, the help lines stay on the page, and a report that was not sent says so there', () => {
  const s = page(); assert.match(s, /length < \(loud \? 1 : 10\)/); assert.match(s, /sos\.lines\.map/); assert.match(s, /accessibilityRole="alert"[^\n]*not_sent/); assert.match(s, /disabled=\{sending\}/);
});
test('Speak Up about a person: they can be blocked there, with a second tap', () => { const s = page(); assert.match(s, /if \(!blockSure\) return setBlockSure\(true\)/); assert.match(s, /block\(person, true\)/); });
test('a chat and a person in Hush lead to report and block, also with the safety section off', () => {
  assert.match(r('chat/screens/Chats.tsx'), /<ChatSafety c=\{c\} show=\{show\} \/><\/CollapsibleSection>\s*: !c\.group && !c\.self && !c\.request && c\.members\[0\]\?\.id \? <CRow[^\n]*navigate\('SpeakUp', \{ target: \{ type: 'user'/);
  assert.match(r('chat/screens/HushPerson.tsx'), /d\.me \|\| d\.request \? null[^\n]*navigate\('SpeakUp', \{ target: \{ type: 'user', id: u\.id/);
});
test('Silent Check: a call for help can be ended, and a friend can write where calls are off', () => { const s = r('screens/extras/B17.tsx'); assert.match(s, /silent\/\$\{c\.id\}\/end/); assert.match(s, /\{calls \? <Btn small icon="mic"/); assert.match(s, /write\(a\.target!\.id\)/); });
test('"Block or report" in a chat\'s menu opens the report page with its Block row, not the top of the chat settings', () => {
  const s = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8'); assert.match(s, /'Block or report'\), danger: true, onPress: \(\) => navigation\.navigate\('SpeakUp', \{ target: \{ type: 'user', id: c\.members\[0\]\.id \} \}\)/);
});
