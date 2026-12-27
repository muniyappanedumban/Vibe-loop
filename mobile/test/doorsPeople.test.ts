import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const r = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');
// Parts for privacy and safety that live on the phone (27 Dec): off = not drawn, nothing kept, nothing asked
test('each stays closed until its own switch is on', () => {
  assert.match(r('screens/VibeSafe.tsx'), /features\.vibeSafe === true/); assert.match(r('screens/VibeSafe.tsx'), /if \(!on\) return /);
  assert.match(r('engines/guard.ts'), /if \(!feature\('privateGuard'\)\) return words;/);      // the words go out as typed
  assert.match(r('lib/linksOpened.ts'), /rememberLink = \(url: string\) => \{ if \(!feature\('linksOpened'\)\) return;/); assert.match(r('screens/MoreParts.tsx'), /on = useSwitch\('linksOpened'\); return on \?/);
  assert.match(r('lib/linksOpened.ts'), /onForgetAccount\(id => \{ AsyncStorage\.removeItem\(key\(id\)\)/);      // the list leaves with the account
  assert.match(r('components/ScamShield.tsx'), /more = useSwitch\('shieldMore'\)/); assert.match(r('components/ContactPicker.tsx'), /allOn = useSwitch\('contactsPickAll'\)/); assert.match(r('components/ContactPicker.tsx'), /\{allOn \? |allOn &&/);
  assert.match(r('lib/sectionSwitches.ts'), /SafetyNumber: 'safetyNumbers'/); assert.match(r('chat/screens/Chats.tsx'), /safetyNumOn = useFeature\('safetyNumbers'\)/);
  assert.match(r('chat/vault.tsx'), /on: feature\('hiddenVault'\)/);
});
