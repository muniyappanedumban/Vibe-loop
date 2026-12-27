// A reaction to a Story really goes to its author, "sent" is said only after the server took it, and a screen reader hears a name, not a number (walk of 27 Dec).
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { reactionName, REACTIONS, VIBEMOJI } from '../src/lib/vibemoji'; import { mojiToText, parseMoji } from '../src/lib/mojiText';
const read = (f: string) => readFileSync(new URL('../src/' + f, import.meta.url), 'utf8');

test('every reaction has a name', () => { for (const m of VIBEMOJI) assert.match(reactionName(m.id), /^[A-Z][a-z]+ [A-Z]/); for (const r of REACTIONS) assert.equal(reactionName(r.id), r.label); });
test('a reaction as words: our emoji here, a normal emoji on an older app', () => { const t = mojiToText('vibe', 7, VIBEMOJI[6].category); assert.ok(t.length > 2); assert.ok(parseMoji(t).some((p: any) => p.moji === 7 && p.pack === 'vibe')); });
test('the Story page sends it, then says so', () => {
  const s = read('screens/Social.tsx'), f = s.slice(s.indexOf('const reactTo = '), s.indexOf('const openId = '));
  assert.match(f, /await mayGoPlain\([\s\S]*await apiCall\('POST', `\/sparks\/\$\{sid\}\/reply`[\s\S]*setSent\(id\)[\s\S]*catch[\s\S]*reaction_not_sent/);
  assert.equal(s.match(/setSent\((?!null)/g)!.length, 1); assert.doesNotMatch(s, /onPress=\{\(\) => setSent\(/);
  assert.match(s, /online\(\) && viewersOn && sp\.by !== 'me' \? <Ev motionKey="glow\.quick_reactions"/);      // never on one's own Story, or where a reply is closed
});
test('no reaction is read out as a number', () => { for (const f of ['screens/Social.tsx', 'screens/Chains.tsx', 'chat/screens/Chats.tsx']) assert.doesNotMatch(read(f), /`React \$\{/, f); });
test('a chat this phone does not have yet is looked for before it is called gone', () => assert.match(read('chat/screens/Chats.tsx'), /if \(!has\(\)\) await chat\.refreshConvs\(\);[\s\S]{0,220}setNo\(x\.ready \? 'gone'/));
