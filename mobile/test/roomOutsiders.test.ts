import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { outsiderRows } from '../src/lib/roomOutsiders.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
const p = [{ id: 'u9', name: 'Ona' }]; const r = (o: object) => outsiderRows([{ id: 'cv_r', title: 'Plans', ...o }]);
test('nobody listed: nothing shown (not an admin, or no outsiders)', () => { assert.deepEqual(r({}), []); assert.deepEqual(r({ outsiders: [], myRole: 'owner' }), []); });
for (const myRole of ['owner', 'admin']) test(`room ${myRole}: may remove, from that room`, () => assert.equal(r({ outsiders: p, myRole })[0].path, '/conv/cv_r/members/u9'));
for (const myRole of ['member', 'none', undefined]) test(`room ${myRole}: no remove, and it says who can`, () => { const x = r({ outsiders: p, myRole })[0]; assert.equal(x.path, null); assert.match(x.sub, /only a room admin/); });
test('same person in two rooms: two lines, own keys', () => { const x = outsiderRows([{ id: 'a', title: 'A', outsiders: p }, { id: 'b', title: 'B', outsiders: p }]); assert.equal(new Set(x.map(y => y.key)).size, 2); });
const s = __RFS(new URL('../src/chat/screens/GroupInfo.tsx', import.meta.url), 'utf8');
test('only for admins; removing takes a second tap and uses the remove route', () => { assert.match(s, /\{admin \? outsiderRows\(rooms\)\.map/); assert.match(s, /sure === o\.key \? removeOutsider\(o\.path\) : setSure\(o\.key\)/); assert.match(s, /call\('DELETE', path\)/); });
