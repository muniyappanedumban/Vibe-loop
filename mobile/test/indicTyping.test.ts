// R162 typing help for more Indian scripts: our own letter rules on the phone, a suggestion only, OFF unless features.indicTyping === true and the person picked a script.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { byRules, suggest, SCRIPTS, SCRIPT_NAMES } from '../src/lib/indicTyping';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
test('common words come out in each script', () => {
  const cases: [string, any, string][] = [['amma', 'te', 'అమ్మ'], ['nenu', 'te', 'నేను'], ['dil', 'te', 'దిల్'], ['namaskaram', 'te', 'నమస్కరం'], ['avan', 'ml', 'അവൻ'], ['amma', 'ml', 'അമ്മ'],
    ['bhaalo', 'bn', 'ভালো'], ['kem', 'gu', 'કેમ'], ['shabad', 'pa', '\u0A36\u0A2C\u0A26'], ['kannada', 'kn', 'ಕನ್ನಡ'], ['odia', 'or', 'ଓଡ଼ିଆ']];
  for (const [w, s, want] of cases) assert.equal(byRules(w, s), want, `${s} ${w}`);
});
test('a script without its own v writes b, and a final consonant is closed where the script needs it', () => {
  assert.equal(byRules('valo', 'bn'), 'বলো'); assert.equal(byRules('dil', 'gu'), 'દિલ'); assert.equal(byRules('dil', 'kn'), 'ದಿಲ್');
});
test('every letter stays inside its own script, for every script', () => {
  const block: Record<string, [number, number]> = { bn: [0x980, 0x9ff], pa: [0xa00, 0xa7f], gu: [0xa80, 0xaff], or: [0xb00, 0xb7f], te: [0xc00, 0xc7f], kn: [0xc80, 0xcff], ml: [0xd00, 0xd7f] };
  for (const s of SCRIPTS) for (const w of ['namaste', 'dhanyavaad', 'kshama', 'shri', 'chhota', 'pyaar', 'ghar', 'jhanda', 'xerox', 'zindagi', 'fan'])
    for (const ch of byRules(w, s)) { const c = ch.codePointAt(0)!; assert.ok(c >= block[s][0] && c <= block[s][1], `${s} ${w} ${ch} U+${c.toString(16)}`); }
});
test('only plain Roman words get a suggestion, and only with a script picked', () => {
  assert.equal(suggest('hello amma', null), null); assert.equal(suggest('hello amma', 'xx' as any), null); assert.equal(suggest('call 9876', 'te'), null);
  assert.deepEqual(suggest('hello amma', 'te'), { from: 'amma', to: 'అమ్మ' }); assert.equal(Object.keys(SCRIPT_NAMES).length, SCRIPTS.length);
});
test('OFF unless the admin switches it on; the picker and the chip read the same switch', () => {
  assert.match(at('../src/chat/screens/Chats.tsx'), /features as any\)\.indicTyping === true/); assert.match(at('../src/chat/screens/HushSettings.tsx'), /features as any\)\.indicTyping === true/);
  assert.match(at('../../backend/app/config_resolver.py'), /"tanglishTyping", "indicTyping",/);
});
test('one chip at a time: with a script picked, the Hindi and Tamil chips step aside', () => {
  const c = at('../src/chat/screens/Chats.tsx');
  assert.match(c, /const picked = indicOn && !!typingScript && SCRIPTS\.includes\(typingScript\);/);   // an unknown stored value counts as none
  assert.match(c, /\{tanglishOn && !picked && mode === 'text'/); assert.match(c, /\{hinglishOn && !picked && mode === 'text'/);
});
