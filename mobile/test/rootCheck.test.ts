// L1528: the rooted-phone check runs only while rootedWarning is on, only warns, and sends nothing.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const sec = readFileSync(new URL('../src/screens/Security.tsx', import.meta.url), 'utf8');
const chk = readFileSync(new URL('../src/lib/rootCheck.ts', import.meta.url), 'utf8');
test('asked only while the switch is on; a warning row, nothing blocked or sent', () => {
  assert.match(sec, /if \(rootOn\) require\('\.\.\/lib\/rootCheck'\)\.rootedNow\(\)/);
  assert.match(sec, /\{rootOn && rooted \? <Card/);
  assert.doesNotMatch(chk, /call\(|fetch\(/);
  assert.match(chk, /if \(Platform\.OS === 'web'\) return null;/);
});
test('one warning per install after start, with one button; the app goes on', () => {
  const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');
  assert.match(app, /if \(feature\('rootedWarning'\) === true\) return require\('\.\/src\/lib\/rootCheck'\)\.warnOnce\(\)/);
  assert.match(chk, /AsyncStorage\.getItem\(TOLD\)/); assert.match(chk, /await notify\(/);      // the app's own window: one button that closes it
  assert.doesNotMatch(chk, /signOut|exitApp|throw /);
});
