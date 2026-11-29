// One start of the app as its own process, on a "disk" kept in a file: node test/real/cold.mjs <diskfile> <script JSON>. Prints what is there at the end.
// steps: read = how the storage answers reads (ok | fail | hang | slow), then in/out/switch/queue/wait/ok, and kill (exit at once).
import './hooks.mjs';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
globalThis.__DEV__ = true; const at = p => new URL('../../src/' + p, import.meta.url).href; const P = await import('./phone.mjs');
const [file, script] = process.argv.slice(2); const { read = 'ok', platform = 'ios', steps = [], cut = Infinity, late = 0 } = JSON.parse(script);
if (existsSync(file)) for (const [k, v] of Object.entries(JSON.parse(readFileSync(file, 'utf8')))) P.__disk.set(k, v);
P.Platform.OS = platform; globalThis.sessionStorage = { getItem: k => P.__disk.get('S:' + k) ?? null, setItem: (k, v) => P.__disk.set('S:' + k, v), removeItem: k => P.__disk.delete('S:' + k) };
let writes = 0; globalThis.__w = async (_, k) => { if (++writes > cut) await new Promise(() => {}); if (late && k?.includes('-new.')) await new Promise(r => setTimeout(r, late)); };   // write number cut + 1 never answers: the app was killed there
let mode = read; P.__reading(k => mode === 'fail' ? Promise.reject(new Error('read')) : mode === 'hang' ? new Promise(() => {}) : mode === 'late' ? new Promise(r => setTimeout(r, 200)) : mode === 'slow' ? new Promise(r => setTimeout(r, 60)) : undefined);
const { READ_MS } = await import(at('lib/safeStorage.ts')); Object.assign(READ_MS, { ms: 80, again: 15, max: 30 }); const J = await import(at('lib/sessionJournal.ts')); J.JOURNAL_MS.ms = 60;
let answer = null, answered = new Promise(r => { answer = r; }), renewal = null, ended = [];
globalThis.fetch = async (u, o) => { if (String(u).endsWith('/auth/refresh')) { const yes = await answered; return { status: yes ? 200 : 401, ok: yes, headers: { get: () => null }, json: async () => (yes ? { token: 'newtok', refreshToken: 'newrt' } : {}) }; } if (String(u).endsWith('/auth/logout')) ended.push(o?.headers?.authorization); return ({ status: 200, ok: true, headers: { get: () => null }, json: async () => ({}) }); }; globalThis.WebSocket = class { close() {} send() {} };
const SC = await import(at('lib/accountScope.ts')); const moves = []; SC.onEnter(i => moves.push(i)); SC.onLeave(() => moves.push(SC.scope().account));
const api = await import(at('lib/api.ts')); const ob = await import(at('lib/outbox.ts')); const acc = id => ({ id, handle: '@' + id, name: id, hue: 1 }); const wait = ms => new Promise(r => setTimeout(r, ms)); let error = null; const did = [];
const end = () => { const s = api.useSession.getState(); writeFileSync(file, JSON.stringify(Object.fromEntries(P.__disk))); console.log(JSON.stringify({ moves, writes, did, ended, mem: s.accounts.map(a => a.id), active: s.activeId, ready: api.sessionDisk.ready(), items: ob.useOutbox.getState().items.map(i => i.id), error })); process.exit(0); };
const step = async ([op, x, v = '']) => { try {
  if (op === 'in') await api.saveAccountToken(acc(x), 'tok' + x + v, 'rt' + x + v);
  else if (op === 'par') { await Promise.all(x.map(step)); return; }
  else if (op === 'renew') { renewal = api.refreshAccess(); await wait(5); } else if (op === 'answer') { answer(x === 'yes'); await renewal; await wait(5); } else if (op === 'both') { answer(x[0] === 'yes'); await Promise.all([renewal, ...x.slice(1).map(step)]); return; } else if (op === 'out') await api.forgetAccount(x); else if (op === 'switch') await api.activateAccount(x);
  else if (op === 'queue') ob.useOutbox.setState(s => ({ items: [...s.items, { id: x, account: x[0], kind: 'msg', path: '/x', body: {}, status: 'failed', at: 1, label: 'x' }] }));
  else if (op === 'signout') await (await import(at('lib/sync.ts'))).signOut(); else if (op === 'wait') await wait(x); else if (op === 'read') mode = x; else if (op === 'nowrite') P.__failing(k => !k.startsWith('vibeloop.token') && x); else if (op === 'kill') end();
  did.push(op + (x ?? '')); } catch (e) { error = e.message; } };
await Promise.race([(async () => { if (cut < Infinity || script.includes('"settle"')) await wait(15); for (const s of steps) await step(s); })(), wait(cut < Infinity ? 700 : 60_000)]);
await wait(20); end();
