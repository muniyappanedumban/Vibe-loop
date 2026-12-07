import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sealList } from '../src/lib/sealList.ts';
import { sealSpec } from '../src/theme/sealSpec.ts';
const known = (t: string) => !!sealSpec(t);
test('seals beside a name: known ones, each once, at most three', () => {
  assert.deepEqual(sealList({ seals: [{ type: 'realmark' }, { type: 'realmark', from: 'badge' }, { type: 'from_the_future' }, { type: 'seva' }, { type: 'pro' }, { type: 'maker' }] }, known), ['realmark', 'seva', 'pro']);
  for (const x of [null, undefined, {}, { seals: null }, { seals: [null as any, { type: 5 as any }] }]) assert.deepEqual(sealList(x as any, known), []);
});
test('strictly OFF, per side, also for a saved copy', () => { const s = readFileSync('src/components/Seals.tsx', 'utf8'); assert.match(s, /f\.trust === true && f\[side === 'glow' \? 'sealsGlow' : 'sealsHush'\] === true/); });
test('a group has no seals of its first member', () => { const s = readFileSync('src/chat/screens/Chats.tsx', 'utf8'); assert.equal(s.split('<Seals').length - 1, 2); assert.match(s, /c\.group \? undefined : <Seals/); assert.match(s, /c\.group \? null : <Seals/); });
