// R164: a big group comes with its first members and memberCount; the rest a page at a time, names by id.
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';

const asked: string[] = []; let answer: (p: string) => any = () => ({ items: [], next: null, users: [] });
const person = (i: number) => ({ id: `u${String(i).padStart(4, '0')}`, name: `Person ${i}`, handle: `@p${i}`, hue: 1 });
const code = stripTypeScriptTypes(readFileSync(new URL('../src/chat/groupMembers.ts', import.meta.url), 'utf8')).replace(/^import .*$/gm, '');
const names = [...code.matchAll(/^export (?:const|async function|function) (\w+)/gm)].map(x => x[1]);
const m: any = new Function('call', 'useSession', 'create', 'useEffect', 'onLeave', 'same', 'scope', '$t', `${code.replace(/^export /gm, '')}; return { ${names.join(', ')} };`)(
  async (_: string, p: string) => { asked.push(p); return answer(p); }, { getState: () => ({ activeId: 'me' }) }, () => () => (() => ({})), () => {}, () => {}, () => true, () => 1, (_: string, en: string) => en);
beforeEach(() => { asked.length = 0; });
const big = { id: 'c1', group: true, members: [person(1), person(2)], memberCount: 1001 };

test('a server without the members table: everybody is there, nothing is asked', async () => {
  const c = { id: 'c1', group: true, members: [person(1), person(2)] };
  assert.equal(m.memberTotal(c), 3); assert.equal(m.partOfMembers(c), false); assert.deepEqual(m.missingNames(c, {}, ['u0009']), []);
  assert.equal((await m.allMembers(c)).length, 2); assert.equal(asked.length, 0);
});
test('a small group counted by the server is whole', () => assert.equal(m.partOfMembers({ ...big, memberCount: 3 }), false));
test('1,000 people come in pages, each once and never me', async () => {
  const all = [...Array.from({ length: 1000 }, (_, i) => person(i + 1)), { id: 'me', name: 'Me', handle: '@me', hue: 1 }].sort((a, b) => (a.id < b.id ? -1 : 1));
  answer = p => { const q = new URLSearchParams(p.split('?')[1]), rest = all.filter(x => x.id > (q.get('after') ?? '')), page = rest.slice(0, Number(q.get('limit'))); return { items: page.map(x => x.id), users: page, next: rest.length > page.length ? page[page.length - 1].id : null }; };
  const got = await m.allMembers(big); assert.equal(got.length, 1000); assert.equal(new Set(got.map((x: any) => x.id)).size, 1000); assert.ok(!got.some((x: any) => x.id === 'me')); assert.equal(asked.length, 3);
});
test('only names that are missing are asked, at most 100 at once', () => {
  assert.deepEqual(m.missingNames(big, { u0005: null }, ['me', 'u0001', 'u0005', 'u0007', 'u0007', '']), ['u0007']);
  assert.equal(m.missingNames(big, {}, Array.from({ length: 300 }, (_, i) => `x${i}`)).length, 100);
});
test('one person is "1 member"', () => { assert.equal(m.memberWords(1), '1 member'); assert.equal(m.memberWords(1001), '1001 members'); });
