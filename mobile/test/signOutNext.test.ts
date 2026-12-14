// Signing out of or deleting one account opens the next one on the phone; the sign-in page is only for a phone with none left.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL('../src/screens/' + p, import.meta.url), 'utf8');
test('delete, take a break, sign out here: the next account opens', () => {
  assert.equal(src('Privacy.tsx').split("activeId ? 'Main' : 'SignIn'").length, 4); assert.match(src('IdCheck.tsx'), /activeId \? 'Main' : 'SignIn'/); assert.match(src('Security.tsx'), /activeId \? 'Main' : 'SignIn'/); assert.match(src('Extras.tsx'), /await signOut\(\); if \(useSession\.getState\(\)\.activeId\) return/);
});
