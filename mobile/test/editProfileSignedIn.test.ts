// Edit profile said "Sign in to edit your profile" to a signed-in person (sweep 12 Dec): it read online() once, before the saved
// session arrived. It must follow the session as it changes.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
test('Edit profile follows the session reactively, not online() read once', () => {
  const s = readFileSync('src/screens/EditProfile.tsx', 'utf8');
  assert.match(s, /const signedIn = useSession\(x => x\.mode === 'online' && !!x\.token\)/);
  assert.match(s, /if \(!signedIn\) return <Screen>/);
  assert.doesNotMatch(s, /if \(!online\(\)\) return <Screen>/);
});
