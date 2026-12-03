// lib/blocked and lib/edge themselves, run: only call(), the session and the stores are fakes (edgeCore and gone are the real ones).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import * as edgeCore from '../src/lib/edgeCore.ts';
import * as gone from '../src/lib/gone.ts';
const load = (f: string, deps: Record<string, any>) => {
  const names: string[] = []; const js = stripTypeScriptTypes(readFileSync(new URL('../src/lib/' + f, import.meta.url), 'utf8')).replace(/^import (\{[^}]*\}) from ('[^']+');/gm, 'const $1 = require($2);').replace(/\bimport\(('[^']+')\)/g, 'Promise.resolve(require($1))')
    .replace(/^export ((?:async )?function|const) (\w+)/gm, (_: string, k: string, n: string) => { names.push(n); return `${k} ${n}`; }); const m = { exports: {} as any };
  new Function('require', 'exports', 'module', js + `\n;Object.assign(exports, { ${names.join(', ')} });`)((p: string) => { if (!(p in deps)) throw new Error('not faked: ' + p); return deps[p]; }, m.exports, m); return m.exports;
};
const store = (v: any) => ({ getState: () => v, setState: (p: any) => { Object.assign(v, typeof p === 'function' ? p(v) : p); } });
type Ask = { m: string; p: string; b: any; yes: (a: any) => void; no: (e: any) => void };
function world(net = true) {
  const asked: Ask[] = []; const loaded: string[] = []; const s = {
    session: { activeId: 'A' as string | null },
    social: { blocked: ['z'], restricted: ['r'], following: ['u1', 'u2'], requested: ['u1'], posts: [{ id: 'p1', by: 'u1', comments: [] }, { id: 'p2', by: 'u2', comments: [{ by: 'u1' }, { by: 'u3' }] }], sparks: [{ by: 'u1' }, { by: 'u2' }], lives: [{ by: 'u1' }], creators: [{ id: 'u1' }, { id: 'u2' }], chats: [] },
    app: { notices: [{ by: 'u1' }, { by: 'u2' }] },
    chat: { ready: true, convs: [{ id: 'c1', group: false, members: [{ id: 'u1' }] }, { id: 'c2', group: false, members: [{ id: 'u2' }] }], msgs: { c1: [1], c2: [2] }, older: { c1: true }, friends: [{ id: 'u1' }], incoming: [], outgoing: [], statuses: [{ by: 'u1' }] },
    outbox: { items: [{ id: 'o1', account: 'A', path: '/conv/c1/messages', status: 'queued' }, { id: 'o2', account: 'A', path: '/conv/c2/messages', status: 'queued' }] },
    rt: { presence: { u1: 1, u2: 1 }, typing: { c1: { u1: 1 }, c2: { u2: 1 } } } };
  const api = { call: (m: string, p: string, b: any) => new Promise((yes, no) => { asked.push({ m, p, b, yes, no }); }), online: () => net, useSession: store(s.session) };
  const edge = load('edge.ts', { './api': api, './edgeCore': edgeCore });
  const lib = load('blocked.ts', { './api': api, './edge': edge, './gone': gone, './sync': { refresh: () => { loaded.push('refresh'); } }, './outbox': { useOutbox: store(s.outbox) }, './realtime': { useRealtime: store(s.rt) }, '../store/useSocial': { useSocial: store(s.social) }, '../store/useStore': { useStore: store(s.app) }, '../chat/useChat': { useChat: store(s.chat), chat: { loadAll: async () => { loaded.push('chats'); } } } });
  const all = () => { const { session, ...r } = s; return JSON.stringify(r); };
  return { s, asked, loaded, lib, all };
}
const tick = () => new Promise(r => setTimeout(r, 5));
const go = (p: Promise<void>) => { const r: { state: string; e?: any } = { state: 'open' }; p.then(() => { r.state = 'done'; }, e => { r.state = 'failed'; r.e = e; }); return r; };
const kinds = [['block', true], ['block', false], ['restrict', true], ['restrict', false]] as const;
const start = (w: ReturnType<typeof world>, kind: 'block' | 'restrict', want: boolean) => { if (!want) (kind === 'block' ? w.s.social.blocked : w.s.social.restricted).push('u1'); const before = w.all(); return { before, r: go(w.lib[kind]('u1', want)) }; };
for (const [kind, want] of kinds) {
  const name = `${want ? '' : 'un'}${kind}`;
  test(`${name}: one request that says the wanted state; nothing moves and nothing is loaded before its answer`, async () => {
    const w = world(); const { before, r } = start(w, kind, want); await tick(); assert.deepEqual(w.asked.map(a => [a.m, a.p, a.b]), [['POST', `/edges/${kind}/u1`, { on: want }]]);
    assert.equal(w.all(), before); assert.equal(r.state, 'open'); assert.deepEqual(w.loaded, []); w.asked[0].yes({ on: want }); await tick(); assert.equal(r.state, 'done'); assert.notEqual(w.all(), before); assert.equal(w.asked.length, 1);
  });
  test(`${name}: refused, lost, or answered with something else: an error, and every store as before`, async () => {
    for (const [end, how] of [[Object.assign(new Error('No.'), { status: 403 }), 'no'], [Object.assign(new Error('Busy'), { status: 500 }), 'no'], [new Error('network'), 'no'], [{ on: !want }, 'yes'], [{}, 'yes'], [null, 'yes']] as [any, 'yes' | 'no'][]) {
      const w = world(); const { before, r } = start(w, kind, want); await tick(); for (let i = 0; i < edgeCore.EDGE_TRIES; i++) { w.asked[i]?.[how](end); await tick(); }
      assert.equal(r.state, 'failed', JSON.stringify(end)); assert.equal(w.all(), before); assert.deepEqual(w.loaded, []);
    }
  });
  test(`${name}: another account is active at the answer: nothing of theirs moves, nothing is loaded`, async () => {
    for (const other of ['B', null]) { const w = world(); const { before, r } = start(w, kind, want); await tick(); w.s.session.activeId = other; w.asked[0].yes({ on: want }); await tick(); assert.notEqual(r.state, 'open'); assert.equal(w.all(), before); assert.deepEqual(w.loaded, []); }
  });
  test(`${name}: offline or signed out: said, nothing sent, nothing moved`, async () => {
    for (const w of [world(false), (() => { const x = world(); x.s.session.activeId = null; return x; })()]) { const { before, r } = start(w, kind, want); await tick(); assert.equal(r.state, 'failed'); assert.match(r.e.message, /nothing was changed/); assert.equal(w.asked.length, 0); assert.equal(w.all(), before); }
  });
  test(`${name}: a second tap while the first runs sends nothing more`, async () => { const w = world(); const { r } = start(w, kind, want); const r2 = go(w.lib[kind]('u1', want)); await tick(); assert.equal(w.asked.length, 1); w.asked[0].yes({ on: want }); await tick(); assert.deepEqual([r.state, r2.state], ['done', 'done']); assert.equal(w.asked.length, 1); });
}
test('block confirmed: gone from every store, others stay', async () => {
  const w = world(); const r = go(w.lib.block('u1', true)); await tick(); w.asked[0].yes({ on: true }); await tick(); assert.equal(r.state, 'done'); const { social: o, chat: c, app, outbox, rt } = w.s as any;
  assert.deepEqual(o.blocked, ['z', 'u1']); assert.deepEqual(o.following, ['u2']); assert.deepEqual(o.requested, []); assert.deepEqual(o.posts.map((p: any) => [p.id, p.comments.length]), [['p2', 1]]); assert.deepEqual([o.sparks.length, o.lives.length, o.creators.length], [1, 0, 1]);
  assert.deepEqual(c.convs.map((x: any) => x.id), ['c2']); assert.deepEqual(Object.keys(c.msgs), ['c2']); assert.deepEqual([c.friends, c.statuses], [[], []]); assert.deepEqual(app.notices, [{ by: 'u2' }]);
  assert.deepEqual(outbox.items.map((i: any) => [i.id, i.status, i.error]), [['o1', 'failed', gone.STOPPED], ['o2', 'queued', undefined]]); assert.deepEqual(rt, { presence: { u2: 1 }, typing: { c2: { u2: 1 } } });
});
test('unblock confirmed: only the mark goes; it asks again for what may be seen', async () => { const w = world(); w.s.social.blocked.push('u1'); const r = go(w.lib.block('u1', false)); await tick(); w.asked[0].yes({ on: false }); await tick(); await tick(); assert.equal(r.state, 'done'); assert.deepEqual(w.s.social.blocked, ['z']); assert.deepEqual(w.s.social.following, ['u1', 'u2']); assert.equal(w.s.chat.convs.length, 2); assert.deepEqual(w.loaded, ['refresh', 'chats']); });
test('restrict confirmed: marked once, unmarked again; nothing else moves', async () => { const w = world(); for (const [want, is] of [[true, ['r', 'u1']], [true, ['r', 'u1']], [false, ['r']]] as [boolean, string[]][]) { go(w.lib.restrict('u1', want)); await tick(); w.asked[w.asked.length - 1].yes({ on: want }); await tick(); assert.deepEqual(w.s.social.restricted, is); } assert.equal(w.s.social.posts.length, 2); assert.deepEqual(w.s.social.blocked, ['z']); });
test('both tries of an older server that turned the block over: not shown before the confirmed one', async () => { const w = world(); const before = w.all(); const r = go(w.lib.block('u1', true)); await tick(); w.asked[0].yes({ on: false }); await tick(); assert.equal(w.all(), before); assert.equal(r.state, 'open'); w.asked[1].yes({ on: true }); await tick(); assert.equal(r.state, 'done'); assert.deepEqual(w.s.social.blocked, ['z', 'u1']); });
test('another account between two tries: nothing more is sent as theirs, and the tap fails', async () => { for (const [kind, want] of kinds) { const w = world(); const { before, r } = start(w, kind, want); await tick(); w.s.session.activeId = 'B'; w.asked[0].yes({ on: !want }); await tick(); assert.equal(w.asked.length, 1); assert.equal(r.state, 'failed'); assert.equal(w.all(), before); } });
