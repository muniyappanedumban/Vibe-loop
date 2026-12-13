import test from 'node:test';
import assert from 'node:assert/strict';
import { hushBadge } from '../src/lib/counts';
import { inInbox, moodPeople, rowsOf, sideOf, unreadOf, type InboxConv, type Pick } from '../src/chat/inbox';
import { ACTION_W, CANCEL_AT, REPLY_AT, cancels, clampX, pullX, restAt, sideways } from '../src/lib/swipeRules';

const c = (id: string, o: Partial<InboxConv> = {}): InboxConv => ({ id, title: id, unread: 0, last: { at: 1 }, ...o });
const all = [c('hush1', { module: 'hush', unread: 2, last: { at: 5 } }), c('old'), c('odd', { module: 'GLOW' }), c('glow1', { module: 'glow', unread: 3, last: { at: 9 } }), c('gask', { module: 'glow', request: true }),
  c('hask', { request: true, unread: 1 }), c('pin', { pinned: true, last: { at: 0 } }), c('arch', { archived: true, unread: 4 }), c('vault', { unread: 7 }), c('grp', { group: true, muted: true, unread: 9, last: { at: 3 } })];
const pick = (o: Partial<Pick> = {}): Pick => ({ side: 'hush', glowOn: true, shown: id => id !== 'vault', marked: [], filter: 'all', q: '', view: 'chats', ...o });
const ids = (o: Partial<Pick> = {}) => rowsOf(all, pick(o)).map(x => x.id);

test('a Hush chat never shows in Glow, in any list, filter or search', () => {
  for (const view of ['chats', 'requests', 'archived'] as const) for (const filter of ['all', 'unread', 'groups', 'pinned', 'muted', 'family']) for (const q of ['', 'h', 'o', 'a', 'old'])
    for (const id of ids({ side: 'glow', view, filter, q })) assert.equal(all.find(x => x.id === id)!.module, 'glow', `${id} ${view} ${filter} ${q}`);
  assert.equal(sideOf({}), 'hush'); assert.equal(sideOf({ module: 'GLOW' }), 'hush');      // unknown mark: private side
  assert.deepEqual(ids({ side: 'glow' }), ['glow1']); assert.deepEqual(ids({ side: 'glow', view: 'requests' }), ['gask']);
});
test('every chat is in exactly one inbox; with Glow messages off, Hush has them all and Glow none', () => {
  for (const x of all) assert.equal(Number(inInbox(x, 'hush', true)) + Number(inInbox(x, 'glow', true)), 1);
  for (const x of all) { assert.equal(inInbox(x, 'hush', false), true); assert.equal(inInbox(x, 'glow', false), false); }
});
test('pinned first, then newest; requests, archived and vault chats are not in the list', () => {
  assert.deepEqual(ids(), ['pin', 'hush1', 'grp', 'old', 'odd']);
  assert.deepEqual(ids({ view: 'requests' }), ['hask']); assert.deepEqual(ids({ view: 'archived' }), ['arch']);
  assert.deepEqual(ids({ filter: 'unread' }), ['hush1', 'grp']); assert.deepEqual(ids({ filter: 'unread', marked: ['old'] }), ['hush1', 'grp', 'old']); assert.deepEqual(ids({ filter: 'groups' }), ['grp']);
});
test('a search finds archived chats and people, never requests or the vault', () => {
  assert.deepEqual(ids({ q: 'arch' }), ['arch']); assert.deepEqual(ids({ q: 'hask' }), []); assert.deepEqual(ids({ q: 'vault' }), []);
  assert.deepEqual(rowsOf([c('x', { members: [{ name: 'Asha', handle: '@asha' }] })], pick({ q: ' ASH ' })).map(x => x.id), ['x']);
});
test('the two unread numbers never mix', () => {
  assert.equal(unreadOf(all, 'glow', true, []), 3); assert.equal(unreadOf(all, 'hush', true, ['vault']), 2); assert.equal(unreadOf(all, 'hush', false, ['vault']), 5);
  assert.equal(unreadOf(all, 'glow', false, []), 0); assert.equal(unreadOf(all, 'hush', true, null), 0);      // vault not read yet: no number
});
test('Moods: one line per person, newest first, mine apart', () => {
  const r = moodPeople([{ by: 'me', at: 1 }, { by: { id: 'a' }, at: 2 }, { by: { id: 'a' }, at: 4 }, { by: { id: 'b' }, at: 3 }, { by: { id: 'me1' }, at: 5 }], 'me1');
  assert.deepEqual(r.mine.map(x => x.at), [5, 1]); assert.deepEqual(r.others.map(x => x.at), [4, 3]);
});
test('finger rules: a scroll is not a swipe, and a row opens only past half', () => {
  assert.equal(sideways(30, 20), false); assert.equal(sideways(30, 5), true); assert.equal(sideways(8, 0), false);
  assert.equal(restAt(ACTION_W, 1, 2), ACTION_W); assert.equal(restAt(20, 1, 2), 0); assert.equal(restAt(-2 * ACTION_W, 1, 2), -2 * ACTION_W); assert.equal(restAt(-ACTION_W + 1, 1, 2), 0); assert.equal(restAt(200, 0, 2), 0);
  assert.equal(clampX(999, 1, 2), ACTION_W); assert.equal(clampX(-999, 1, 2), -2 * ACTION_W); assert.ok(ACTION_W >= 44);
  assert.equal(pullX(-50), 0); assert.ok(pullX(500) >= REPLY_AT); assert.equal(cancels(300, 300 - CANCEL_AT), true); assert.equal(cancels(300, 250), false); assert.equal(cancels(300, 400), false);
});

test('the Hush number on the switch leaves Glow chats out only when Glow has its own inbox', () => {
  const convs = [{ id: 'a', unread: 2 }, { id: 'b', unread: 5, module: 'glow' }]; const n = (on: boolean, vault: string[] | null = []) => hushBadge({ convs, loaded: true, vault, pulse: null, only: c => inInbox(c, 'hush', on) });
  assert.equal(n(true), 2); assert.equal(n(false), 7); assert.equal(n(true, ['a']), 0); assert.equal(n(true, null), 0);
});
