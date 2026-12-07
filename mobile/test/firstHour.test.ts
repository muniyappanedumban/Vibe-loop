import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('the phone asks about notifications only after our own words', () => {
  assert.doesNotMatch(src('chat/screens/Parity.tsx'), /registerPush\(/); const p = src('lib/push.ts');
  assert.match(p, /mayAsk\(\)\.then\(yes => \(yes \? registerPush\(\) : null\)\)/); assert.match(p, /at === 'GetStarted'/);
});
test('Get started goes on after following people: the notification step comes after it', () => assert.match(src('screens/GetStarted.tsx'), /await next\('follow'\)/));
test('picking a photo asks for no permission, and a refused camera or microphone has a way back', () => {
  assert.doesNotMatch(src('lib/media.ts'), /requestMediaLibraryPermissions/); for (const f of ['lib/media.ts', 'chat/VoiceNote.tsx']) assert.match(src(f), /offInSettings\('/);
});
