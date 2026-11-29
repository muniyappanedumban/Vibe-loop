import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { chatSync } from '../src/lib/chatSync.ts';
import { gateSync } from '../src/lib/gateSync.ts';
import { PAGE } from '../src/lib/msgPages.ts';
const mk = (may: () => boolean) => { let rows: any[] = Array.from({ length: PAGE * 3 }, (_, i) => ({ id: 'm' + i, at: i })); const n = { page: 0, set: 0 };
  const s = gateSync(chatSync<any>({ page: async () => { n.page++; return rows.slice(-PAGE); }, get: () => rows, set: (_, r) => { n.set++; rows = r; }, older: () => true, account: () => 'a', random: () => 0.5 }), () => may()); return { s, n }; };
test('closed: no loader asks the server or touches the list', async () => { const { s, n } = mk(() => false); await s.open('v'); await s.resync('v'); await s.loadOlder('v'); await s.refreshMsg('v', 'm1'); assert.equal(await s.sweep('v', 1e12), false); s.markStale(); assert.deepEqual(n, { page: 0, set: 0 }); });
for (const [k, f] of Object.entries({ open: (s: any) => s.open('v'), resync: (s: any) => s.resync('v'), loadOlder: (s: any) => s.loadOlder('v'), refreshMsg: (s: any) => s.refreshMsg('v', 'm1'), sweep: (s: any) => s.sweep('v', 1e12) }))
  test('open: ' + k + ' works as before', async () => { const { s, n } = mk(() => true); await f(s); assert.ok(n.page > 0); });
test('the function list is complete: a new loader in chatSync must be decided here', () => { const s = chatSync<any>({} as any); assert.deepEqual(Object.keys(s).sort(), ['loadOlder', 'markStale', 'open', 'put', 'refreshMsg', 'reset', 'resync', 'sweep']); });
test('the chat store has only the gated one', () => { const t = readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8'); assert.equal([...t.matchAll(/chatSync(?:<\w+>)?\(/g)].length, 1); assert.match(t, /const sync = gateSync\(chatSync/); assert.equal([...t.matchAll(/'GET', `\/conv\/\$\{\w+\}\/messages/g)].length, 1, 'one place reads messages'); });
test('locked during a resync, edited and added meanwhile: after the PIN the list is current before it is marked read', async () => {
  let rows: any[] = [], server: any[] = [{ id: 'a', at: 1, text: 'old' }], may = true, go: any, hold: Promise<void> | null = null;
  const s = gateSync(chatSync<any>({ page: async () => { const p = server.map(x => ({ ...x })); if (hold) await hold; return p; }, get: () => rows, set: (_, r) => { rows = r; }, older: () => false, account: () => 'x' }), () => may);
  await s.open('v'); hold = new Promise(r => { go = r; }); const running = s.resync('v'); may = false;
  server = [{ id: 'a', at: 1, text: 'EDITED' }, { id: 'b', at: 2, text: 'new' }]; s.put('v', server[0]); await s.open('v'); assert.ok(!rows.some(r => r.id === 'b'));
  may = true; const un = s.resync('v').then(() => s.open('v')); hold = null; go(); await Promise.all([running, un]);
  assert.deepEqual(rows.map(r => r.text), ['EDITED', 'new']);
});
test('an edit further up than the newest page, pushed while locked, is kept by the running resync', async () => {
  let may = true, go: any, hold: Promise<void> | null = null; const all = Array.from({ length: PAGE + 5 }, (_, i) => ({ id: 'm' + i, at: i + 1, text: 'old' })); let rows: any[] = [...all];
  const s = gateSync(chatSync<any>({ page: async (_, c) => { const l = (c ? all.filter(m => m.at < c.at) : all).slice(-PAGE).map(x => ({ ...x })); if (hold) await hold; return l; }, get: () => rows, set: (_, r) => { rows = r; }, older: () => true, account: () => 'x' }), () => may);
  await s.open('v'); await s.loadOlder('v'); assert.ok(rows.some(r => r.id === 'm1')); hold = new Promise(r => { go = r; }); const p = s.resync('v'); may = false; s.put('v', { ...all[1], text: 'EDITED' }); may = true; const u = s.resync('v').then(() => s.open('v')); hold = null; go(); await Promise.all([p, u]);
  assert.equal(rows.find(r => r.id === 'm1').text, 'EDITED');
});
test('after the PIN: resync, then the newest page, then read', () => assert.match(readFileSync(new URL('../src/components/VaultGate.tsx', import.meta.url), 'utf8'), /resync\(chat\)\.then\(\(\) => chatApi\.openConv\(chat\)\)\.then\(\(\) => chatApi\.markRead\(chat\)\)/));
