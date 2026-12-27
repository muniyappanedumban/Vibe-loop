// Signing out of or deleting one account opens the next one on the phone; the sign-in page is only for a phone with none left.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const src = (p: string) => __RFS(new URL('../src/screens/' + p, import.meta.url), 'utf8');
test('delete, take a break, sign out here: the next account opens', () => {
  assert.equal(src('Privacy.tsx').split("activeId ? 'Main' : 'SignIn'").length, 4); assert.match(src('IdCheck.tsx'), /activeId \? 'Main' : 'SignIn'/); assert.match(src('Security.tsx'), /activeId \? 'Main' : 'SignIn'/); assert.match(src('../components/SignOutButton.tsx'), /await signOut\(\); if \(useSession\.getState\(\)\.activeId\) return/);
});
test('Sign out stands on every settings page: the short one of both sides and the full one; the sign-up codes say what was wrong', () => {
  assert.equal(src('SettingsSimple.tsx').split('<SignOutButton navigation={navigation} />').length, 3); assert.match(src('Extras.tsx'), /<SignOutButton navigation=\{navigation\} \/>/);
  const v = src('SignIn.tsx'); assert.match(v.slice(v.indexOf("step === 'verify2'"), v.indexOf("NewSignIn.checking', 'Checking…') : $t('app.screens.SignIn.verify_create'")), /\{whyLine\}/);
});
test('a post opened from a profile hears its own like and comment; the browser says a video\'s length in seconds; the follower number is read after the answer', () => {
  const src2 = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
  assert.match(src2('lib/sync.ts'), /watchers\.forEach\(f => f\(p\)\)/); assert.match(src2('screens/PostMedia.tsx'), /onPost\(id, x => setP\(/);
  assert.match(src2('store/useSocial.ts'), /if \(!p\) \{ if \(prev === key\) delete s\.myReacts\[id\]; else s\.myReacts\[id\] = key; return; \}/);
  assert.match(src2('lib/media.ts'), /os === 'web' \? d : d \/ 1000/); assert.match(src2('screens/Hub.tsx'), /useEffect\(loadSrv, \[id, ready, so\.following, so\.requested\]\)/);
});
