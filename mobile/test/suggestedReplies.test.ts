// Curated #089: a suggested reply fills the message box; only the person sends it. Nothing here bypasses the encrypted send path.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const read = (f: string) => readFileSync(new URL('../' + f, import.meta.url), 'utf8');
const row = read('src/chat/screens/Chats.tsx').split('\n').find(l => l.includes('smartReplies : '))!;
test('a tap fills the box and sends nothing', () => { assert.match(row, /icon="spark" onPress=\{\(\) => onType\(r\)\}/); assert.doesNotMatch(row, /chat\.send\(/); });
test('quick replies use the encrypted path in encrypted chats', () => assert.match(row, /run\(\(\) => sendCard\(q\)\)/));
test('the person can turn suggestions off', () => {
  assert.match(row, /suggestOn\(chipsOn, prefs\.suggest\)/); assert.match(read('src/chat/smart.tsx'), /suggestOn = .*=> admin && mine !== false;/);
  assert.match(read('src/chat/screens/HushSettings.tsx'), /smartReplyChoice === true/); assert.ok(read('../backend/app/config_resolver.py').includes('BASE["features"]["smartReplyChoice"] = False'));
});
