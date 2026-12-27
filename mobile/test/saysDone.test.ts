// "Sent", "saved", "done" is said only after the server took it (27 Dec: a Story reaction said "sent" since November and sent nothing).
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync, readdirSync } from 'node:fs';
const src = new URL('../src/', import.meta.url).pathname, read = (f: string) => readFileSync(src + f, 'utf8');
const files = readdirSync(src, { recursive: true }).map(String).filter(f => /\.tsx$/.test(f));
// the functions of the stores that write in the background: nobody hears whether the server took it, so nothing may be claimed right after them
const quiet = ['store/useStore.ts', 'store/useSocial.ts'].flatMap(f => [...read(f).matchAll(/^  (\w+): (?:async )?(?:\([^)]*\)|\w+) => [^\n]*\bbg\(/gm)].map(m => m[1]));
const CLAIM = String.raw`(?:show|flash|setMsg|setSent|setDone|setSaved)\(`;

test('the list of quiet writes is read', () => { assert.ok(quiet.includes('setPrivacy') && quiet.length > 8, quiet.join()); assert.ok(!quiet.includes('withdraw') && !quiet.includes('addVersionB')); });
test('no page claims something right after a write that nobody waits for', () => {
  const bad: string[] = [], re = new RegExp(String.raw`\b(?:st|so|store|getState\(\))\.(${quiet.join('|')})\([^;\n]*\);\s*${CLAIM}[^;\n]*\b(?:sent|saved|added|removed|done|shared|posted|withdrawn|updated)\b`, 'gi');
  for (const f of files) for (const m of read(f).matchAll(re)) bad.push(f + ': ' + m[0].slice(0, 120));
  assert.deepEqual(bad, []);
});
test('no button claims "sent" or "shared" as the only thing it does', () => {
  const bad: string[] = [];
  for (const f of files) for (const m of read(f).matchAll(/onPress=\{\(\) => (?:setSent|setShared|setPosted)\((?!null|false|!|'')[^)]*\)\}/g)) bad.push(f + ': ' + m[0]);
  assert.deepEqual(bad, []);
});
test('the live line may be down: a party says so and keeps the words', () => {
  assert.match(read('screens/Chains.tsx'), /if \(!rtSend\(\{ type: 'party\.next'[^\n]*not_sent[^\n]*raji_added/);
  const p = read('screens/PartyParts.tsx'), i = p.indexOf("if (!rtSend({ type: 'party.say'"); assert.ok(i > 0 && p.indexOf("setTxt('')", i) > p.indexOf('not_sent', i));
});
test('withdrawn is said after the server withdrew it', () => { assert.match(read('store/useStore.ts'), /withdraw: async loopId => \{ const r: any = online\(\) \? await must<any>\('POST'/); assert.match(read('screens/Payouts.tsx'), /st\.withdraw\(l\.id\)\.then\(\(\) => show\('Withdrawn/); });
