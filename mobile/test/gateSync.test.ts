import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { chatSync } from '../src/lib/chatSync.ts';
import { gateSync } from '../src/lib/gateSync.ts';
import { PAGE } from '../src/lib/msgPages.ts';
const mk = (may: () => boolean) => { let rows: any[] = Array.from({ length: PAGE * 3 }, (_, i) => ({ id: 'm' + i, at: i })); const n = { page: 0, set: 0 };
  const s = gateSync(chatSync<any>({ page: async () => { n.page++; return rows.slice(-PAGE); }, get: () => rows, set: (_, r) => { n.set++; rows = r; }, older: () => true, account: () => 'a', random: () => 0.5 }), () => may()); return { s, n }; };
test('closed: no loader asks the server or touches the list', async () => { const { s, n } = mk(() => false); await s.open('v'); await s.resync('v'); await s.loadOlder('v'); await s.refreshMsg('v', 'm1'); assert.equal(await s.sweep('v', 1e12), false); s.put('v', { id: 'm1', at: 1 }); s.markStale(); assert.deepEqual(n, { page: 0, set: 0 }); });
for (const [k, f] of Object.entries({ open: (s: any) => s.open('v'), resync: (s: any) => s.resync('v'), loadOlder: (s: any) => s.loadOlder('v'), refreshMsg: (s: any) => s.refreshMsg('v', 'm1'), sweep: (s: any) => s.sweep('v', 1e12) }))
  test('open: ' + k + ' works as before', async () => { const { s, n } = mk(() => true); await f(s); assert.ok(n.page > 0); });
test('the function list is complete: a new loader in chatSync must be decided here', () => { const s = chatSync<any>({} as any); assert.deepEqual(Object.keys(s).sort(), ['loadOlder', 'markStale', 'open', 'put', 'refreshMsg', 'reset', 'resync', 'sweep']); });
test('the chat store has only the gated one', () => { const t = readFileSync(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8'); assert.equal([...t.matchAll(/chatSync(?:<\w+>)?\(/g)].length, 1); assert.match(t, /const sync = gateSync\(chatSync/); assert.equal([...t.matchAll(/'GET', `\/conv\/\$\{\w+\}\/messages/g)].length, 1, 'one place reads messages'); });
