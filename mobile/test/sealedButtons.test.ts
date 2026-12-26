// Every composer button that sends words, run with its real code from Chats.tsx: encrypted in both kinds of encrypted chat, unchanged in a normal one.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { stripTypeScriptTypes } from 'node:module';
const src = readFileSync(new URL('../src/chat/screens/Chats.tsx', import.meta.url), 'utf8');
/** From the first `{` at or after `at` to its partner. */
const block = (at: number) => { let d = 0; for (let i = src.indexOf('{', at); i < src.length; i++) { if (src[i] === '{') d++; else if (src[i] === '}' && --d === 0) return [src.indexOf('{', at), i + 1] as const; } throw new Error('no end'); };
const js = (code: string) => stripTypeScriptTypes(`const x = ${code};`).replace(/^const x = /, '').replace(/;\s*$/, '');
const fn = (name: string) => { const a = src.indexOf(`const ${name} = `); if (a < 0) return null; const body = src.indexOf('=> ', a); const end = src[body + 3] === '{' ? block(body)[1] : src.indexOf(';\n', body); return js(src.slice(a + `const ${name} = `.length, end)); };
const handler = (anchor: string, prop: string) => { const a = src.indexOf(anchor); assert.ok(a > 0, anchor); const [s, e] = block(src.indexOf(prop + '={', a)); const code = src.slice(s + 1, e - 1);
  if (/^\w+$/.test(code)) { const d = src.indexOf(`const ${code} = async () => {`); if (d > 0) { const [, end] = block(src.indexOf('{', d)); return js(src.slice(src.indexOf('= ', d) + 2, end)); } }   // a named handler shared by two buttons
  return js(code); };
const BUTTONS: [string, string, string, string][] = [
  ['quick reply', 'prefs.quick.map(q => <CChip', 'onPress', 'on my way'], ['BubbleMoji', '<SuggestBar text={txt} kind="bubble"', 'onPick', '[[b:7]]'],
  ['Place Drop', 'Chats.place_drop"', 'onPress', '[[place]]'], ['ID Card', 'Chats.id_card"', 'onPress', '[[id]]'], ['Mystery Drop', 'Chats.mystery_drop"', 'onPress', '[[mystery:secret]]'], ['Together Timer', 'Chats.together_timer_1h"', 'onPress', '[[timer]]'],
  ['My stickers', '<StickerStudio', 'onSend', '[[s:0.0.Hi]]']];
async function press(anchor: string, prop: string, mode: 'box' | 'v3' | 'normal') {
  const log: any[] = []; const no = () => {}; const p = async (f: any) => f();
  const env: any = { id: 'c1', q: 'on my way', r: 'Yes!', txt: 'secret', sealed: mode !== 'normal', v3: mode === 'v3', v3Ready: true, c: { members: [{ id: 'u2', name: 'A' }] }, urgentNext: false, silentOn: false, silentNext: false, expSec: 0,
    chat: { sendOrKeep: async (_c: string, _t: string, _m: any, now: () => Promise<any>) => (await now()) ?? {}, send: async (...a: any[]) => { log.push(['plain', ...a]); }, sendSealed: async (_: string, t: string) => { log.push(['v3', t]); }, sendEncrypted: async (_: string, __: string, t: string) => { log.push(['box', t]); return {}; } },
    run: p, show: no, setTxt: no, onType: no, setAttach: no, opening: no, setNewDevs: no, setUrgentNext: no, setSilentNext: no, setKeyTurn: no, keyChangedWarning: no, NewDeviceError: class {}, stickerToken: () => '[[b:7]]',
    customToken: () => '[[s:0.0.Hi]]', guardWords: async (t: string) => t,
    tok: { place: () => '[[place]]', id: () => '[[id]]', mystery: (t: string) => `[[mystery:${t}]]`, timer: () => '[[timer]]' }, useSession: { getState: () => ({ activeId: 'u1', accounts: [{ id: 'u1', handle: '@a', name: 'A' }] }) },
    askPlace: async (L: any) => L.requestForegroundPermissionsAsync(),
    placeNow: async () => ({ lat: 13, lng: 80, name: '' }), $t: (_k: string, en: string) => en,
    Location: { requestForegroundPermissionsAsync: async () => ({ granted: true }), getCurrentPositionAsync: async () => ({ coords: {} }), reverseGeocodeAsync: async () => [] } };
  const ev = (code: string) => new Function('env', `with (env) { return (${code}); }`)(env);
  for (const n of ['sendText', 'sendCard']) { const f = fn(n); if (f) env[n] = ev(f); }
  await ev(handler(anchor, prop))(7); await new Promise(r => setTimeout(r, 5)); return log;
}
for (const [name, anchor, prop, text] of BUTTONS) {
  for (const mode of ['box', 'v3'] as const) test(`${name}: encrypted (${mode})`, async () => assert.deepEqual(await press(anchor, prop, mode), [[mode, text]]));
  test(`${name}: a normal chat is unchanged`, async () => assert.deepEqual(await press(anchor, prop, 'normal'), [['plain', 'c1', { text }]]));
}
test('no other button sends bare words', () => {
  const bare = [...src.matchAll(/chat\.send\(id, \{/g)].map(m => { const [a, e] = block(m.index!); return src.slice(a, e); }).filter(b => !/kind:|viewOnce:/.test(b));
  assert.deepEqual(bare.map(b => b.slice(0, 18)), ['{ text, ...meta, .', '{ text }', '{ text: mine, priv']);   // sendText, sendCard and a private reply, all only when the chat isn't encrypted
});
test('Edit is not offered on an encrypted message; cards are drawn from the opened text', () => {
  assert.match(src, /sel\.kind === 'text' && !sel\.enc && !sel\.deleted \? <CChip (?:key="edit" )?icon="edit"/); assert.match(src, /const said = \(msg\.enc \? msg\.plain : msg\.text\) \?\? '';/); assert.match(src, /\|\| !!parseToken\(said\)(;| \|\| \(hushedNow && )/);
});
test('a voice note or paper that can be sealed is sealed, and is never sent open after a failure', () => {
  assert.match(src, /if \(sealMediaRef\.current\) return sendSealedFile\(/); assert.match(src, /if \(sealMedia\) \{[^\n]*return sendSealedFile\(\{[^\n]*kind: 'paper' \}\); \}/);
  const sb = readFileSync(new URL('../src/chat/SealedBubble.tsx', import.meta.url), 'utf8');
  assert.match(sb, /SEALABLE_NOTES\.includes\(f\.mime\) \? <Note/); assert.match(sb, /end = ENDS\[f\.mime\]/);   // the ending comes from the kind, not from the sender's name
});
test('a No or a failed send never erases what was typed; voice and planned messages ask or hide first', () => {
  assert.doesNotMatch(src, /\)\)\.then\(\(\) => (?:\{ )?setTxt\(''\)/); assert.match(src, /if \(!sealed \|\| sealMedia \|\| voiceOk\.current\) \{ voiceTold\.current = voiceOk\.current; voiceOk\.current = false; return voice\.start\(\); \}/);
  assert.match(readFileSync(new URL('../src/chat/PlannedStrip.tsx', import.meta.url), 'utf8'), /!m\.notSent && !m\.enc && m\.text != null/);
});
