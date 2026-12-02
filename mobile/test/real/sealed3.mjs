// R23 step 2: a GROUP with three REAL Sealed engines through the REAL API. A shares with B and C; C leaves; A's next message must
// use a NEW group session that C can't open, while B still can. Run like sealed2.mjs with C_TOKEN/C_ID and CONV = a 3-person group.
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
      if (m.do === 'seal') { let enc; try { enc = await S.sealMessage(m.conv, m.members, m.text); }
        catch (e) { if (!(e instanceof S.NewDeviceError)) throw e; for (const d of e.devices) await S.decideDevice(d.userId, d.deviceId, true); enc = await S.sealMessage(m.conv, m.members, m.text); }
        process.send({ step: 'sealed', enc }); }
      if (m.do === 'open') { await S.syncSealed(); process.send({ step: 'opened', text: await S.openMessage(m.conv, { id: m.id, senderId: m.from, at: Date.now(), enc: { v: 3, megolm: m.enc } }) }); }
      if (m.do === 'sync') { await S.syncSealed(); process.send({ step: 'synced' }); }
    } catch (e) { process.send({ step: 'error', error: String(e?.stack ?? e).slice(0, 1500) }); }
  });
} else {
  const kid = r => { const c = fork(me, [r], { env: process.env, execArgv: [] }); const q = []; c.on('message', m => q.push(m)); return { c, next: async () => { for (let i = 0; i < 600 && !q.length; i++) await new Promise(r => setTimeout(r, 50)); return q.shift(); } }; };
  const A = kid('A'), B = kid('B'), C = kid('C'); let fail = 0; const t = (n, c) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fail++; };
  const st = [await A.next(), await B.next(), await C.next()]; t('three engines start', st.every(x => x?.ok));
  for (const k of [B, C, A]) { k.c.send({ do: 'sync' }); await k.next(); }
  const conv = process.env.CONV, { A_ID, B_ID, C_ID } = process.env;
  A.c.send({ do: 'seal', conv, members: [B_ID, C_ID], text: 'to all three' }); const s1 = await A.next(); t('A seals to the group', !!s1?.enc);
  B.c.send({ do: 'open', conv, id: 'g1', from: A_ID, enc: s1?.enc }); C.c.send({ do: 'open', conv, id: 'g1', from: A_ID, enc: s1?.enc });
  const [b1, c1] = [await B.next(), await C.next()]; t('B and C both read it', b1?.text === 'to all three' && c1?.text === 'to all three');
  A.c.send({ do: 'seal', conv, members: [B_ID], text: 'after C left' }); const s2 = await A.next(); t('A seals after C left', !!s2?.enc);
  t('a NEW group session was started (rotation)', s1?.enc?.session_id && s2?.enc?.session_id && s1.enc.session_id !== s2.enc.session_id);
  B.c.send({ do: 'open', conv, id: 'g2', from: A_ID, enc: s2?.enc }); C.c.send({ do: 'open', conv, id: 'g2', from: A_ID, enc: s2?.enc });
  const [b2, c2] = [await B.next(), await C.next()]; t('B still reads it', b2?.text === 'after C left'); t('C (left) can NOT read it', c2?.text == null);
  for (const x of [s1, b1, c1, s2, b2, c2]) if (x?.step === 'error') console.log(x.error);
  [A, B, C].forEach(k => k.c.kill()); process.exit(fail ? 1 : 0);
}
