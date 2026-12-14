import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
// R172/R183 (owner OK 12 Dec): expo-contacts only on tap, behind features.contactsPicker (OFF); nothing is uploaded until Find.
const s = readFileSync(new URL('../src/screens/FindByNumber.tsx', import.meta.url), 'utf8');
test('contacts are read only on tap, after the permission prompt, behind the switch', () => {
  assert.match(s, /features as any\)\.contactsPicker === true/);
  assert.match(s, /\{pickOn \? <Btn small title=\{\$t\("app\.screens\.FindByNumber\.pick_contacts"/);
  assert.match(s, /requestPermissionsAsync\(\);\s*\n\s*if \(status !== 'granted'\) return/);
  { const i = s.indexOf('const pickContacts'); assert.doesNotMatch(s.slice(i, s.indexOf('\n  };', i)), /call</); }   // fills the box only
});
test('package and permission text are declared', () => {
  assert.match(readFileSync(new URL('../package.json', import.meta.url), 'utf8'), /"expo-contacts": "~58\./);
  assert.match(readFileSync(new URL('../app.json', import.meta.url), 'utf8'), /\["expo-contacts", \{ "contactsPermission": /);
});
