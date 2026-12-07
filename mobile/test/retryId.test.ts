import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { arrived, retryId, refusedByServer } from '../src/lib/retryId';
const src = (f: string) => readFileSync(new URL(`../src/${f}`, import.meta.url), 'utf8');
test('a comment sent again keeps its id until it has arrived', () => {
  const a = retryId('p1::hi'); assert.equal(retryId('p1::hi'), a); assert.notEqual(retryId('p1::other'), a); assert.match(a, /^[\w-]{3,40}$/);   // the server's rule
  arrived('p1::hi'); assert.notEqual(retryId('p1::hi'), a);      // saying it again on purpose is a new comment
});
test('when things go wrong: words come back, and waiting ends', () => {
  assert.match(src('store/useSocial.ts'), /kept\?\.\(\); \}[^\n]*\n\s*throw e/); assert.match(src('screens/LiveRoom.tsx'), /setTxt\(now => now \|\| t\)/);
  assert.match(src('chat/screens/Parity.tsx'), /"No answer"[\s\S]{0,80}62_000/);
  for (const f of ['chat/screens/People.tsx', 'chat/screens/ChatGames.tsx', 'chat/screens/Chats.tsx']) assert.match(src(f), /Try again"\)\} onPress=\{(open|load|look)\}/, f);
});

test('only a real refusal empties a sign-in box', () => {
  for (const status of [400, 401, 403, 422]) assert.equal(refusedByServer({ status }), true);
  for (const status of [0, 408, 429, 500, 503]) assert.equal(refusedByServer({ status }), false);
  assert.equal(refusedByServer(undefined), false);
});
