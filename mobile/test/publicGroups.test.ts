// R44 #2 public group CHATS (decision B): OFF by default, labelled apart from Hoods, fixed categories, join or ask, bans for admins.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs';
import { CATEGORIES, publicGroupsOn, joinResult, LABEL_GROUP, LABEL_HOOD, catLabel } from '../src/lib/publicGroups.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const read = (p: string) => __RFS(new URL('../src/' + p, import.meta.url), 'utf8');
test('OFF unless exactly true; the twelve server categories', () => {
  assert.equal(publicGroupsOn({}), false); assert.equal(publicGroupsOn({ publicGroups: true }), true);
  assert.deepEqual([...CATEGORIES], ['friends', 'study', 'work', 'neighbourhood', 'hobbies', 'sports', 'music', 'faith', 'parents', 'health', 'local_business', 'other']);
  assert.equal(catLabel('local_business'), 'Local business');
});
test('join answer: open the chat, or the admins were asked', () => { assert.deepEqual(joinResult({ id: 'cv1' }), { open: 'cv1' }); assert.deepEqual(joinResult({ requested: true }), { asked: true }); });
test('the words keep a public group chat apart from a Hood; no member list in discovery', () => {
  assert.notEqual(LABEL_GROUP, LABEL_HOOD); const d = read('chat/screens/PublicGroups.tsx');
  assert.match(d, /\/groups\/discover\?q=/); assert.match(d, /\/groups\/\$\{g\.id\}\/join/); assert.doesNotMatch(d, /members\.map|\.members\b/);
  assert.match(d, /Not the same as a \$\{LABEL_HOOD\}/);
});
test('admins: visibility, category, ban and unban live in group info', () => {
  const g = read('chat/screens/GroupInfo.tsx');
  for (const k of ['/visibility`, { visibility: \'private\' }', '/bans/${m.id}`, { reason:', "'GET', `/conv/${cid}/bans`", "'DELETE', `/conv/${cid}/bans/${b.userId}`"]) assert.ok(g.includes(k), k);
});
test('ban rows use the server shape {userId, name} (vibeloop2)', () => { const g = read('chat/screens/GroupInfo.tsx'); assert.match(g, /key=\{b\.userId\}/); assert.doesNotMatch(g, /bans\/\$\{b\.id\}/); });
