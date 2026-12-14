// The day-after "add your email" card: behind features.addEmailReminder, the server says when, Home mounts it once.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const card = readFileSync('src/components/AddEmailCard.tsx', 'utf8'); const home = readFileSync('src/screens/Social.tsx', 'utf8');
test('the card is off unless the switch is on and the server asks for it', () => {
  assert.match(card, /addEmailReminder === true/); assert.match(card, /if \(!on \|\| !show\) return null/); assert.match(card, /remindEmail === true/);
  assert.doesNotMatch(card, /Date\.now|created/);   // the day is the server's to count
});
test('it opens the existing add-email screen and can be put off', () => {
  assert.match(card, /navigate\('ChangeEmail'\)/); assert.match(card, /later\.add\(account\)/);
});
test('Home mounts it once', () => { assert.equal(home.split('<AddEmailCard').length - 1, 1); });
