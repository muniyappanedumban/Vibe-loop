// node test/real/seal.mjs : the real chat store never sends readable words to an encrypted chat. Prints PASS/FAIL; exit 1 on any failure.
import './hooks.mjs';
import assert from 'node:assert/strict';
globalThis.__DEV__ = true; const at = p => new URL('../../src/' + p, import.meta.url).href;
const sent = []; globalThis.fetch = async (url, o = {}) => { const p = new URL(url).pathname; if (o.method === 'POST' || o.method === 'PATCH') sent.push([o.method, p, o.body]); const b = p === '/conv' ? useChat.getState().convs : {}; return { status: 200, ok: true, headers: { get: () => null }, json: async () => b, text: async () => JSON.stringify(b) }; };
globalThis.WebSocket = class { close() {} send() {} };
const api = await import(at('lib/api.ts')); const { useChat, chat } = await import(at('chat/useChat.ts')); const { asker } = await import(at('chat/sealGate.ts')); const { useConfig } = await import(at('lib/config.ts')); const { useOutbox } = await import(at('lib/outbox.ts'));
await api.saveAccountToken({ id: 'A', handle: '@A', name: 'A', hue: 1 }, 'tokA'); await api.activateAccount('A');
useConfig.setState(s => ({ cfg: { ...s.cfg, features: { ...s.cfg.features, e2ee: true } } }));
const conv = (id, e2ee, group = false) => ({ id, e2ee, group, title: id, members: [{ id: 'p' }] }); let asked = 0, answer = false; asker.ask = async () => { asked++; return answer; };
let bad = 0; const t = async (n, f) => { sent.length = 0; asked = 0; answer = false; useOutbox.setState({ items: [] }); useChat.setState({ convs: [conv('sealed', true), conv('normal', false), conv('group', false, true)], msgs: { sealed: [{ id: 'e', enc: {}, from: 'me' }, { id: 'o', text: 'old', from: 'me' }] } }); try { await f(); console.log('PASS', n); } catch (e) { bad++; console.log('FAIL', n, e.message); } };
const out = () => sent.filter(x => /messages/.test(x[1])).length + useOutbox.getState().items.length;
await t('words to an encrypted chat: refused, nothing sent or queued', async () => { await assert.rejects(chat.send('sealed', { text: 'secret' }), /encrypted/); assert.equal(out(), 0); assert.equal(asked, 0); });
await t('an unknown chat: refused', async () => { await assert.rejects(chat.send('nope', { text: 'x' }), /Nothing was sent/); assert.equal(out(), 0); });
for (const [n, b, f] of [['poll', { text: 'q', kind: 'poll', poll: {} }], ['contact', { text: '', kind: 'contact' }], ['GIF', { text: '', kind: 'file', attachment: { url: 'u' } }], ['photo', { text: 'c', kind: 'file' }, { uri: 'x', name: 'n', mime: 'image/jpeg', size: 1 }], ['voice', { text: 'v', kind: 'voice' }, { uri: 'x', name: 'n', mime: 'audio/m4a', size: 1 }]])
  await t(`${n}: asked first; No sends nothing, Yes sends`, async () => { await assert.rejects(chat.send('sealed', b, f), /Not sent/); assert.equal(asked, 1); assert.equal(out(), 0); answer = true; await chat.send('sealed', b, f); assert.ok(out() > 0); });
await t('normal chats and groups: sent, no question', async () => { await chat.send('normal', { text: 'hi' }); await chat.send('group', { text: 'hi' }); assert.equal(sent.filter(x => /messages/.test(x[1])).length, 2); assert.equal(asked, 0); });
await t('edit: an encrypted message never; an older readable one is asked', async () => { await assert.rejects(chat.edit('sealed', 'e', 'new'), /can’t be edited/); await assert.rejects(chat.edit('sealed', 'o', 'new'), /Not sent/); assert.equal(sent.length, 0); });
console.log(bad ? `${bad} bad` : 'all good'); process.exit(bad ? 1 : 0);
