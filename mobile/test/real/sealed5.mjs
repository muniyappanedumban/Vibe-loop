// R23 step 4a, the lost-phone case (vibeloop1): B has two devices (B1, B2). B2 is revoked through the REAL API
// (DELETE /me/sessions/{sid} → forget_device → device_lists.changed). The member list doesn't change, yet A's next message must
// start a new group session: B1 reads it, B2 can NOT. Proves the engine reacts to the device event itself.
// Env: API, CONV (A and B's chat), A_TOKEN/A_ID, B1_TOKEN and B2_TOKEN (two sign-ins of the same person, B_ID).
import { fork } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const me = fileURLToPath(import.meta.url); const [, , role] = process.argv;
if (role) {
  await import('./hooks.mjs'); const P = await import('./phone.mjs'); P.Platform.OS = 'web';
  const at = p => new URL('../../src/' + p, import.meta.url).href;
  const api = await import(at('lib/api.ts')); const S = await import(at('chat/sealed/machine.ts'));
  const tok = process.env[role + '_TOKEN'], uid = process.env[role.startsWith('B') ? 'B_ID' : role + '_ID'];
  api.useSession.setState({ apiUrl: process.env.API, token: tok, mode: 'online', activeId: uid, accounts: [{ id: uid, handle: uid, name: uid, hue: 1 }] });
  process.send({ step: 'started', ok: await S.startSealed(uid, tok) });
  process.on('message', async m => {
    try {
      if (m.do === 'seal') { const go = () => S.sealToConv(m.conv, uid, m.text); let enc; try { enc = await go(); }
        catch (e) { if (!(e instanceof S.NewDeviceError)) throw e; for (const d of e.devices) await S.decideDevice(d.userId, d.deviceId, true); enc = await go(); }
        process.send({ step: 'sealed', enc }); }
      if (m.do === 'open') { await S.syncSealed(); process.send({ step: 'opened', text: await S.openMessage(m.conv, { id: m.id, senderId: m.from, at: Date.now(), enc: { v: 3, megolm: m.enc } }) }); }
      if (m.do === 'offline') {   // the signed-out phone keeps its engine but the server no longer answers it: answer /e2ee/sync with nothing
        const fake = p => (p.includes('/e2ee/sync') ? { next: '', to_device: [], device_lists: { changed: [] }, one_time_key_counts: {} } : p.includes('/keys/query') ? { device_keys: {}, failures: {} }
          : p.includes('/keys/upload') ? { one_time_key_counts: {} } : p.includes('/keys/claim') ? { one_time_keys: {}, failures: {} } : {});
        const real = globalThis.fetch; globalThis.fetch = async (u, o) => (String(u).includes('/e2ee/') ? new Response(JSON.stringify(fake(String(u))), { status: 200, headers: { 'content-type': 'application/json' } }) : real(u, o));
        process.send({ step: 'offline' }); }
      if (m.do === 'sync') { await S.syncSealed(); process.send({ step: 'synced' }); }
      if (m.do === 'call') { process.send({ step: 'called', res: await api.call(m.method, m.path, m.body) }); }
    } catch (e) { process.send({ step: 'error', error: String(e?.stack ?? e).slice(0, 1500) }); }
  });
} else {
  const kid = r => { const c = fork(me, [r], { env: process.env, execArgv: [] }); const q = []; c.on('message', m => q.push(m)); return { c, next: async () => { for (let i = 0; i < 600 && !q.length; i++) await new Promise(r => setTimeout(r, 50)); return q.shift(); } }; };
  const K = Object.fromEntries(['A', 'B1', 'B2'].map(r => [r, kid(r)])); let fail = 0; const t = (n, c) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fail++; };
  const { A, B1, B2 } = K; const conv = process.env.CONV, { A_ID } = process.env;
  const sid = tok => JSON.parse(Buffer.from(tok.split('.')[1], 'base64url').toString()).sid;
  t('three engines start (B signed in twice)', (await Promise.all(Object.values(K).map(k => k.next()))).every(x => x?.ok));
  for (const k of [B1, B2, A]) { k.c.send({ do: 'sync' }); await k.next(); }
  const seal = async text => { A.c.send({ do: 'seal', conv, text }); const s = await A.next(); if (s?.step === 'error') console.log(s.error); return s?.enc; };
  const open = async (k, id, enc) => { k.c.send({ do: 'open', conv, id, from: A_ID, enc }); const o = await k.next(); if (o?.step === 'error') console.log(o.error); return o?.text; };
  const m1 = await seal('before');
  t('both of B\'s devices read the first message', (await open(B1, 'l1', m1)) === 'before' && (await open(B2, 'l1', m1)) === 'before');
  B1.c.send({ do: 'call', method: 'DELETE', path: `/me/sessions/${sid(process.env.B2_TOKEN)}` }); const rv = await B1.next();
  if (rv?.step === 'error') console.log(rv.error.split('\n')[0]); t('B2 is signed out from B1 through the API', rv?.step === 'called');
  A.c.send({ do: 'sync' }); await A.next();
  const m2 = await seal('after');
  t('A\'s next message uses a NEW group session (no member change)', m1?.session_id && m2?.session_id && m1.session_id !== m2.session_id);
  t('B1 reads it', (await open(B1, 'l2', m2)) === 'after');
  t('B2 (signed out) can NOT read it', (await open(B2, 'l2', m2)) == null);
  // Stronger: even with the ciphertext in hand and its engine intact (server answers faked), B2 has no key for the new session.
  B2.c.send({ do: 'offline' }); await B2.next();
  t('B2 can NOT decrypt it even offline with its own engine (no room key was ever sent to it)', (await open(B2, 'l3', m2)) == null);
  t('B2 offline still opens the OLD message (proves the offline path decrypts at all)', (await open(B2, 'l4', m1)) === 'before');
  Object.values(K).forEach(k => k.c.kill()); process.exit(fail ? 1 : 0);
}
