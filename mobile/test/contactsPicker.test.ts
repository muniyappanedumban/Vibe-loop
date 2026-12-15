import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
// R172/R183 (owner OK 12 Dec): expo-contacts only on tap, behind features.contactsPicker (OFF); nothing is uploaded until Find.
const s = readFileSync(new URL('../src/screens/FindByNumber.tsx', import.meta.url), 'utf8'); const p = readFileSync(new URL('../src/components/ContactPicker.tsx', import.meta.url), 'utf8');
test('contacts are read only on tap, after the permission prompt, behind the switch', () => {
  assert.match(s, /const pickOn = useSwitch\('contactsPicker'\) && canPick/); assert.match(s, /\{pickOn \? <><Text[\s\S]*setPicking\(true\)/); assert.match(s, /if \(picking\) return/);
  assert.ok(p.indexOf('requestPermissionsAsync()') < p.indexOf('getContactsAsync(')); assert.match(p, /status !== 'granted'\) return/);
  assert.doesNotMatch(p, /\bcall[<(]|fetch\(/);      // the picker sends nothing; the page looks up only the ticked numbers
  assert.match(p, /import\('expo-contacts\/legacy'\)/); assert.doesNotMatch(p, /import\('expo-contacts'\)/);      // the package's main door throws for these calls since SDK 58
});
test('package and permission text are declared', () => {
  assert.match(readFileSync(new URL('../package.json', import.meta.url), 'utf8'), /"expo-contacts": "~58\./);
  assert.match(readFileSync(new URL('../app.json', import.meta.url), 'utf8'), /\["expo-contacts", \{ "contactsPermission": /);
});
test('the app asks to read contacts, never to change them', () => assert.match(readFileSync(new URL('../app.json', import.meta.url), 'utf8'), /"blockedPermissions": \["android.permission.WRITE_CONTACTS"\]/));
