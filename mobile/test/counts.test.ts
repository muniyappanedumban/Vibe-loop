import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { glowUnread, hushBadge, hushUnread, hushUnreadChats, unreadNotices, visibleNotices } from '../src/lib/counts.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const c = (id: string, unread: number, o: object = {}) => ({ id, unread, ...o });
const ALL = [c('a', 2), c('b', 3, { muted: true }), c('v', 5, { }), c('r', 7, { archived: true }), c('q', 11, { request: true })];
test('only chats the person can see and has not silenced', () => assert.equal(hushUnread(ALL, ['v']), 2));
test('a vault chat never shows, even alone', () => { assert.equal(hushUnread([c('v', 9)], ['v']), 0); assert.equal(hushUnreadChats([c('v', 9)], ['v']), 0); });
test('taking it out of the vault counts it again', () => assert.equal(hushUnread([c('v', 9)], []), 9));
test('vault not read yet: no number at all', () => { assert.equal(hushUnread(ALL, null), 0); assert.equal(hushUnreadChats(ALL, null), 0); });
test('header counts chats, with muted ones, without vault, archive and requests', () => assert.equal(hushUnreadChats(ALL, ['v']), 2));
test('odd numbers do not break it', () => assert.equal(hushUnread([c('a', -3), c('b', NaN), c('d', 1)], []), 1));
const pulse = { chat: 99, detail: { messages: 20, requests: 1, notices: 4 } };
test('badge: phone counts messages, server adds requests and notices', () => assert.equal(hushBadge({ convs: ALL, loaded: true, vault: ['v'], pulse }), 2 + 1 + 4));
test('badge before chats load: server messages only with an empty vault', () => {
  assert.equal(hushBadge({ convs: [], loaded: false, vault: [], pulse }), 25);
  for (const vault of [['v'], null]) assert.equal(hushBadge({ convs: [], loaded: false, vault, pulse }), 5);
});
test('badge before chats load: what waits in the inbox of Glow is not said to be in Hush', () => {
  const p = { detail: { messages: 3, glow: 1, requests: 0, notices: 0 } }, of = (o: object) => hushBadge({ convs: [], loaded: false, vault: [], pulse: p, ...o });
  assert.equal(of({ glowApart: true }), 2); assert.equal(of({}), 3, 'one inbox for both: all of them');
  assert.equal(hushBadge({ convs: [], loaded: false, vault: [], glowApart: true, pulse: { detail: { messages: 3 } } }), 3, 'an older server does not name them');
  assert.equal(hushBadge({ convs: [], loaded: false, vault: [], glowApart: true, pulse: { detail: { messages: 1, glow: 4 } } }), 0, 'never below nothing');
});
test('badge with nothing known', () => { for (const p of [null, undefined, {}, { chat: 7 }]) assert.equal(hushBadge({ convs: [], loaded: false, vault: null, pulse: p }), 0); });
test('tab and switch agree when there is nothing but messages', () => { const v = ['v']; assert.equal(hushBadge({ convs: ALL, loaded: true, vault: v, pulse: { detail: {} } }), hushUnread(ALL, v)); });
test('no other file adds up unread or uses the server total', () => {
  const src = fileURLToPath(new URL('../src', import.meta.url)); const bad: string[] = [];
  for (const f of readdirSync(src, { recursive: true }) as string[]) {
    if (!/\.tsx?$/.test(f) || f.endsWith('lib/counts.ts')) continue;
    const s = __RFS(`${src}/${f}`, 'utf8');
    if (/reduce\([^\n]{0,80}\.unread|\.filter\([^\n]{0,160}\.unread ?>|pulse\.chat|pulse\?\.chat/.test(s)) bad.push(f);
  }
  assert.deepEqual(bad, []);
});

const N = [{ id: 1, module: 'chat', params: { id: 'v' } }, { id: 2, module: 'chat', params: { convId: 'v' } }, { id: 3, module: 'chat', params: { id: 'a' } }, { id: 4, module: 'social', params: { id: 'post1' } }, { id: 5, module: 'chat', params: null }, { id: 6, module: 'chat', params: { id: 'v' }, read: true }];
const ids = (x: any[]) => x.map(n => n.id);
test('a notice about a vault chat is not listed or counted', () => { assert.deepEqual(ids(visibleNotices(N, ['v'])), [3, 4, 5]); assert.equal(unreadNotices(N, ['v']), 3); });
test('before the vault is read no chat notice is listed', () => assert.deepEqual(ids(visibleNotices(N, null)), [4, 5]));
test('empty vault lists everything', () => assert.equal(visibleNotices(N, []).length, 6));
test('Glow bell leaves Hush notices out', () => assert.equal(glowUnread([...N, { module: 'social', read: true }, {}]), 2));
test('older pages are asked for from the last notice, shown or not', () => assert.match(__RFS(fileURLToPath(new URL('../src/screens/System.tsx', import.meta.url)), 'utf8'), /const last = every\[every\.length - 1\]/));
test('odd params are safe', () => assert.equal(visibleNotices([{ params: 5 }, { params: 'v' }, { params: { id: 7 } }, { params: { id: ['v'] } }] as any, ['v']).length, 4));
test('no screen lists or counts raw notices', () => {
  const src = fileURLToPath(new URL('../src', import.meta.url)); const bad: string[] = [];
  for (const f of readdirSync(src, { recursive: true }) as string[]) {
    if (!/\.tsx$/.test(f)) continue;
    for (const [i, l] of __RFS(`${src}/${f}`, 'utf8').split('\n').entries())
      if (/setState/.test(l)) continue;   // writes, not shown
      else if (/(st|s|x)\.notices\.filter\(n => !n\.read/.test(l) || (/\bst\.notices\b/.test(l) && /\.map\(|const all = \[/.test(l) && !/visibleNotices|kind === 'approval'/.test(l))) bad.push(`${f}:${i + 1}`);
  }
  assert.deepEqual(bad, []);
});
