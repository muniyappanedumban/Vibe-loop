import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { hushBadge, hushUnread, hushUnreadChats } from '../src/lib/counts.ts';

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
test('badge with nothing known', () => { for (const p of [null, undefined, {}, { chat: 7 }]) assert.equal(hushBadge({ convs: [], loaded: false, vault: null, pulse: p }), 0); });
test('tab and switch agree when there is nothing but messages', () => { const v = ['v']; assert.equal(hushBadge({ convs: ALL, loaded: true, vault: v, pulse: { detail: {} } }), hushUnread(ALL, v)); });
test('no other file adds up unread or uses the server total', () => {
  const src = fileURLToPath(new URL('../src', import.meta.url)); const bad: string[] = [];
  for (const f of readdirSync(src, { recursive: true }) as string[]) {
    if (!/\.tsx?$/.test(f) || f.endsWith('lib/counts.ts')) continue;
    const s = readFileSync(`${src}/${f}`, 'utf8');
    if (/reduce\([^\n]{0,80}\.unread|\.filter\([^\n]{0,160}\.unread ?>|pulse\.chat|pulse\?\.chat/.test(s)) bad.push(f);
  }
  assert.deepEqual(bad, []);
});
