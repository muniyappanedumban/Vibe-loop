// R23 security properties (vibeloop1): (a) a member who JOINS later can't read earlier messages but reads new ones;
// (b) a member REMOVED through the real API is dropped from the next message: the sender reads the members from the server
// (sealToConv), the test never passes a member list. Four REAL engines (A sender, B stays, C removed, D joins) through the REAL API.
// Env: API, CONV (group of A,B,C), A/B/C/D _TOKEN and _ID.
import { fork } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const me = fileURLToPath(import.meta.url); const [, , role] = process.argv;
if (role) {
  await import('./hooks.mjs'); const P = await import('./phone.mjs'); P.Platform.OS = 'web';
  const at = p => new URL('../../src/' + p, import.meta.url).href;
  const api = await import(at('lib/api.ts')); const S = await import(at('chat/sealed/machine.ts'));
  const tok = process.env[role + '_TOKEN'], uid = process.env[role + '_ID'];
  api.useSession.setState({ apiUrl: process.env.API, token: tok, mode: 'online', activeId: uid, accounts: [{ id: uid, handle: uid, name: uid, hue: 1 }] });
  process.send({ step: 'started', ok: await S.startSealed(uid, tok) });
  process.on('message', async m => {
    try {
      if (m.do === 'seal') { const go = () => S.sealToConv(m.conv, uid, m.text); let enc; try { enc = await go(); }
        catch (e) { if (!(e instanceof S.NewDeviceError)) throw e; for (const d of e.devices) await S.decideDevice(d.userId, d.deviceId, true); enc = await go(); }
        process.send({ step: 'sealed', enc }); }
      if (m.do === 'open') { await S.syncSealed(); process.send({ step: 'opened', text: await S.openMessage(m.conv, { id: m.id, senderId: m.from, at: Date.now(), enc: { v: 3, megolm: m.enc } }) }); }
      if (m.do === 'sync') { await S.syncSealed(); process.send({ step: 'synced' }); }
      if (m.do === 'call') { process.send({ step: 'called', res: await api.call(m.method, m.path, m.body) }); }
    } catch (e) { process.send({ step: 'error', error: String(e?.stack ?? e).slice(0, 1500) }); }
  });
} else {
  const kid = r => { const c = fork(me, [r], { env: process.env, execArgv: [] }); const q = []; c.on('message', m => q.push(m)); return { c, next: async () => { for (let i = 0; i < 600 && !q.length; i++) await new Promise(r => setTimeout(r, 50)); return q.shift(); } }; };
  const K = Object.fromEntries(['A', 'B', 'C', 'D'].map(r => [r, kid(r)])); let fail = 0; const t = (n, c) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fail++; };
  const { A, B, C, D } = K; const conv = process.env.CONV, { A_ID, C_ID, D_ID } = process.env;
  t('four engines start', (await Promise.all(Object.values(K).map(k => k.next()))).every(x => x?.ok));
  for (const k of [B, C, D, A]) { k.c.send({ do: 'sync' }); await k.next(); }
  const seal = async text => { A.c.send({ do: 'seal', conv, text }); const s = await A.next(); if (s?.step === 'error') console.log(s.error); return s?.enc; };
  const open = async (k, id, enc) => { k.c.send({ do: 'open', conv, id, from: A_ID, enc }); const o = await k.next(); if (o?.step === 'error') console.log(o.error); return o?.text; };
  const call = async (method, path, body) => { A.c.send({ do: 'call', method, path, body }); return A.next(); };
  const m = []; for (let i = 1; i <= 3; i++) m.push(await seal('message ' + i));
  t('B and C read messages 1–3', (await open(B, 'm3', m[2])) === 'message 3' && (await open(C, 'm3', m[2])) === 'message 3');
  // (a) D joins after 1–3
  const add = await call('POST', `/conv/${conv}/members`, { ids: [D_ID] }); if (add?.step === 'error') console.log(add.error.split('\n')[0]); t('D is added through the API', add?.step === 'called');
  D.c.send({ do: 'sync' }); await D.next(); A.c.send({ do: 'sync' }); await A.next();
  const m4 = await seal('message 4');
  t('(a) D can NOT read messages 1–3 (joined later)', (await open(D, 'm1', m[0])) == null && (await open(D, 'm2', m[1])) == null && (await open(D, 'm3', m[2])) == null);
  t('(a) D reads message 4', (await open(D, 'm4', m4)) === 'message 4');
  // (b) C removed through the API; A reads members from the server
  const rm = await call('DELETE', `/conv/${conv}/members/${C_ID}`); t('C is removed through the API', rm?.step === 'called');
  A.c.send({ do: 'sync' }); await A.next();
  const m5 = await seal('message 5');
  t('(b) the next message uses a NEW group session', m4?.session_id && m5?.session_id && m4.session_id !== m5.session_id);
  t('(b) C (removed) can NOT read message 5', (await open(C, 'm5', m5)) == null);
  t('(b) B and D read message 5', (await open(B, 'm5', m5)) === 'message 5' && (await open(D, 'm5', m5)) === 'message 5');
  Object.values(K).forEach(k => k.c.kill()); process.exit(fail ? 1 : 0);
}
