import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { KEEP_MS, TAP_MS, sendOnce, shown, unsure } from '../src/lib/sendOnce.ts';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran

const err = (status: number) => Object.assign(new Error('e' + status), { status });
/** A server that keeps one copy per id, like POST /conv/{id}/messages. */
const mk = () => { let n = 0, t = 0; const got = new Map<string, string>(); const s = { t: (x: number) => { t = x; }, got, ids: [] as string[],
  send: sendOnce({ newId: () => 'm_' + ++n, now: () => t, wait: () => new Promise(r => setImmediate(() => setImmediate(r))) }),
  post: (text: string, o: { before?: number; after?: number } = {}) => async (id: string) => { s.ids.push(id); if (o.before) throw err(o.before); if (!got.has(id)) got.set(id, text); if (o.after !== undefined) throw err(o.after); return 'ok'; } }; return s; };

test('sent, but the refresh fails: it was sent', async () => { const s = mk(); for (const st of [500, 403, 0]) assert.equal(await s.send('k', s.post('hi'), async () => { throw err(st); }), 'ok'); });
test('the refresh throws at once, or never ends: still sent', { timeout: 3000 }, async () => { const s = mk(); assert.equal(await s.send('k', s.post('hi'), () => { throw new Error('x'); }), 'ok'); assert.equal(await s.send('k', s.post('hi'), () => new Promise(() => {})), 'ok'); });
test('the answer was lost (5xx, timeout): trying again keeps the id, so one copy', async () => { for (const st of [500, 502, 504, 408, 0]) { const s = mk(); await assert.rejects(s.send('k', s.post('hi', { after: st }), async () => {})); await s.send('k', s.post('hi'), async () => {}); assert.equal(s.got.size, 1, String(st)); assert.equal(s.ids[0], s.ids[1]); } });
test('a clear no: the next try is a new message', async () => { for (const st of [400, 403, 409, 429]) { const s = mk(); await assert.rejects(s.send('k', s.post('hi', { before: st }), async () => {})); await s.send('k', s.post('hi'), async () => {}); assert.notEqual(s.ids[0], s.ids[1], String(st)); assert.equal(s.got.size, 1); } });
test('the same words twice on purpose are two messages', async () => { const s = mk(); await s.send('k', s.post('ok'), async () => {}); await s.send('k', s.post('ok'), async () => {}); assert.equal(s.got.size, 2); });
test('another chat or other words never share an id', async () => { const s = mk(); await assert.rejects(s.send('a', s.post('hi', { after: 500 }), async () => {})); await s.send('b', s.post('hi'), async () => {}); assert.notEqual(s.ids[0], s.ids[1]); });
test('long after, the same words are a new message', async () => { const s = mk(); await assert.rejects(s.send('k', s.post('hi', { after: 500 }), async () => {})); s.t(KEEP_MS); await s.send('k', s.post('hi'), async () => {}); assert.notEqual(s.ids[0], s.ids[1]); });
test('the error carries the id, so the outbox can queue the same message', async () => { const s = mk(); await assert.rejects(s.send('k', s.post('hi', { after: 0 }), async () => {}), (e: any) => e.sendId === s.ids[0]); });
test('unsure', () => { for (const x of [0, undefined, 500, 503, 408]) assert.ok(unsure(x)); for (const x of [400, 401, 403, 404, 409, 413, 429]) assert.ok(!unsure(x)); });
test('shown: a failing refresh is not a failure', async () => { assert.equal(await shown(Promise.reject(err(500))), undefined); });

// ---- the chat store itself: after a write, no refresh may decide the result ----
const src = __RFS(new URL('../src/chat/useChat.ts', import.meta.url), 'utf8');
test('every write in the chat store refreshes through shown()', () => {
  const bad = src.split('\n').filter(l => /call(<[^>]*>)?\('(POST|PATCH|DELETE|PUT)'/.test(l) && /await chat\.(refresh|open|load|town)|await Promise\.all\(\[chat\./.test(l) && !/^\s*\/\//.test(l)).map(l => l.trim().slice(0, 90));
  assert.deepEqual(bad, []);
});
test('send and sendEncrypted go through sendOnce', () => { for (const f of ['send', 'sendEncrypted']) assert.match(src.slice(src.indexOf(`async ${f}(`), src.indexOf(`async ${f}(`) + 1600), /once\(/, f); });
test('once the retry got through, the same words again are a new message', async () => { const s = mk(); await assert.rejects(s.send('k', s.post('ok', { after: 500 }), async () => {})); await s.send('k', s.post('ok'), async () => {}); await s.send('k', s.post('ok'), async () => {}); assert.equal(s.got.size, 2); });

const held = () => { let go: any; const gate = new Promise<void>(r => { go = r; }); return { gate, go }; };
test('a double tap while the first POST is open is one send', async () => { const s = mk(); const h = held(); const post = async (id: string) => { await h.gate; return s.post('hi')(id); }; const a = s.send('k', post, async () => {}); s.t(TAP_MS - 1); const b = s.send('k', post, async () => {}); h.go(); assert.deepEqual(await Promise.all([a, b]), ['ok', 'ok']); assert.equal(s.ids.length, 1); });
test('a double tap whose POST fails: both hear it, with the same id', async () => { const s = mk(); const h = held(); const post = async (id: string) => { await h.gate; return s.post('hi', { after: 0 })(id); }; const r = [s.send('k', post, async () => {}), s.send('k', post, async () => {})].map(p => p.catch((e: any) => e.sendId)); h.go(); assert.deepEqual(await Promise.all(r), ['m_1', 'm_1']); });
test('later than a double tap, although the first POST is still open: two sends', async () => { const s = mk(); const h = held(); const post = async (id: string) => { await h.gate; return s.post('hi')(id); }; const a = s.send('k', post, async () => {}); s.t(TAP_MS); const b = s.send('k', post, async () => {}); h.go(); await Promise.all([a, b]); assert.equal(s.got.size, 2); });
test('right after the answer, even while the list is still refreshing: two sends', { timeout: 3000 }, async () => { const s = mk(); const a = s.send('k', s.post('hi'), () => new Promise(() => {})); await new Promise(r => setImmediate(r)); await s.send('k', s.post('hi'), async () => {}); await a; assert.equal(s.got.size, 2); });
test('other words or another chat at the same moment are their own sends', async () => { const s = mk(); await Promise.all([s.send('a', s.post('1'), async () => {}), s.send('b', s.post('2'), async () => {})]); assert.equal(s.got.size, 2); });
