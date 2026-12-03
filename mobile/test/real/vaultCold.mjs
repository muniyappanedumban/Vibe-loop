// node test/real/vaultCold.mjs <session> <social> <store> <chat cache> <vault> : a cold start with the real stores, each read from storage after so many ms.
import './hooks.mjs';
import assert from 'node:assert/strict';
globalThis.__DEV__ = true; const at = p => new URL('../../src/' + p, import.meta.url).href; const P = await import('./phone.mjs');
const [se, so, st, ca, va] = process.argv.slice(2).map(Number); const wait = ms => new Promise(r => setTimeout(r, ms));
const slow = k => (k === 'vibeloop-session' ? se : k === 'vibeloop-social-v1' ? so : k === 'vibeloop-v1' ? st : k.startsWith('vibeloop-chat-cache') ? ca : 0);
const get = P.default.getItem; P.default.getItem = async k => { await wait(slow(k)); return get(k); };
globalThis.fetch = async () => { throw new TypeError('Network request failed'); }; globalThis.WebSocket = class { send() {} close() {} };   // offline
const put = (k, v) => P.__disk.set(k, typeof v === 'string' ? v : JSON.stringify(v)); const E = JSON.stringify({ salt: 's', pin: 'ws:111111', ids: ['c1'], kdf: { salt: 'k', rounds: 2000 } });
put('vibeloop-session', { state: { accounts: [{ id: 'A', handle: '@A', name: 'A' }, { id: 'B', handle: '@B', name: 'B' }], activeId: 'A', mode: 'online' }, version: 0 }); put('S:vibeloop.token.A', 'tokA'); put('S:vibeloop.vault.v2.A', E);
put('vibeloop-social-v1', { state: { posts: [{ id: 'post of A' }], __owner: 'A' }, version: 0 }); put('vibeloop-v1', { state: { notices: [{ id: 'notice of A' }], __owner: 'A' }, version: 0 }); put('vibeloop-chat-cache-A', { owner: 'A', convs: [{ id: 'c1', title: 'hidden', members: [] }, { id: 'c2', title: 'open', members: [] }], msgs: {} });
const N = 'vibeloop.vault.note'; put(N, { had: ['vibeloop.vault.v2.A'], first: ['A', 'B'] }); put('S:' + N + '.copy', { had: ['vibeloop.vault.v2.A'], first: ['A', 'B'] });
const api = await import(at('lib/api.ts')); const { useChat, chat } = await import(at('chat/useChat.ts')); const { useSocial } = await import(at('store/useSocial.ts')); const { useStore } = await import(at('store/useStore.ts')); await import(at('lib/sync.ts'));
const { vaultStore, START, lists } = await import(at('lib/vaultStore.ts')); const { wireSession, sessionState, storedAccounts } = await import(at('lib/vaultWire.ts')); const { onLeave } = await import(at('lib/accountScope.ts'));
await wait(va); let s = START, left = 0; onLeave(() => { left++; }); const d = { secure: { get: async k => P.__disk.get('S:' + k) ?? null, set: async (k, x) => { P.__disk.set('S:' + k, x); } }, plain: { get: async k => P.__disk.get(k) ?? null, set: async (k, x) => { P.__disk.set(k, x); } }, known: () => sessionState(api.useSession, () => 0, 0), me: () => api.useSession.getState().activeId, signedIn: storedAccounts, chats: () => { const c = useChat.getState(); return c.convsOf ? { account: c.convsOf.account, ids: c.convs.map(x => x.id) } : null; }, clock: () => 0, fast: (a, p) => `${a}:${p}`, newSalt: () => 'n', newKdf: async () => ({ salt: 'k', rounds: 2000 }), wrap: async f => 'w' + f };
const v = vaultStore(d, () => s, p => { s = { ...s, ...p }; }); useChat.subscribe((x, y) => { if (x.convs !== y.convs || x.convsOf !== y.convsOf) v.chatsChanged(); }); onLeave(() => v.lock()); wireSession(api.useSession, v, () => {});
let seen = false; const u = useChat.subscribe(() => { if (useChat.getState().convs.length && s.ready && s.account === 'A' && !lists(s).ids.includes('c1')) seen = true; });
for (let i = 0; i < 60 && !api.useSession.persist.hasHydrated(); i++) await wait(5); await api.loadToken(); await chat.hydrate(); await wait(60); await v.idle(); u();
assert.deepEqual([s.ready, s.why, s.account, lists(s).ids, s.theirs], [true, null, 'A', ['c1'], false], JSON.stringify(s)); assert.equal(seen, false); assert.equal((await v.unlock('111111')).ok, true); assert.equal(s.open, 'real');
assert.equal(left, 0, 'nobody left at a cold start'); assert.deepEqual([useSocial.getState().posts[0]?.id, useStore.getState().notices[0]?.id, useChat.getState().convs.length], ['post of A', 'notice of A', 2], 'what was saved for this account is kept');
console.log('PASS'); process.exit(0);
