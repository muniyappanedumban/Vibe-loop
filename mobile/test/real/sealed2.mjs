// R23 step 1 (design .coord/R23_GROUP_MEDIA_E2EE_DESIGN_vibeloop4.md): two REAL Sealed engines (chat/sealed/machine.ts, vodozemac WASM)
// talk through a REAL API (routes_sealed.py). Run: API=http://127.0.0.1:8793 A_TOKEN=… B_TOKEN=… A_ID=… B_ID=… node test/real/sealed2.mjs
// The two people must share a Hush conversation (the server only gives keys of peers): pass its id as CONV.
// Each side runs in its own child process (the engine is one per process, as on a phone). Prints PASS/FAIL; exit 1 on any failure.
import { fork } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const me = fileURLToPath(import.meta.url); const [, , role] = process.argv;
if (role) {   // ---- child: one device ----
  await import('./hooks.mjs'); const P = await import('./phone.mjs'); P.Platform.OS = 'web';
  const at = p => new URL('../../src/' + p, import.meta.url).href;
  const api = await import(at('lib/api.ts')); const S = await import(at('chat/sealed/machine.ts'));
  const tok = process.env[role + '_TOKEN'], uid = process.env[role + '_ID'];
  api.useSession.setState({ apiUrl: process.env.API, token: tok, mode: 'online', activeId: uid, accounts: [{ id: uid, handle: uid, name: uid, hue: 1 }] });
  const ok = await S.startSealed(uid, tok); process.send({ step: 'started', ok });
  process.on('message', async m => {
    try {
      if (m.do === 'seal') { let enc; try { enc = await S.sealMessage(m.conv, [m.peer], m.text); }
        catch (e) { if (!(e instanceof S.NewDeviceError)) throw e; for (const d of e.devices) await S.decideDevice(d.userId, d.deviceId, true); enc = await S.sealMessage(m.conv, [m.peer], m.text); }
        process.send({ step: 'sealed', enc }); }
      if (m.do === 'open') { await S.syncSealed(); const t = await S.openMessage(m.conv, { id: m.id, senderId: m.from, at: Date.now(), enc: { v: 3, megolm: m.enc } }); process.send({ step: 'opened', text: t }); }
      if (m.do === 'sync') { await S.syncSealed(); process.send({ step: 'synced' }); }
    } catch (e) { process.send({ step: 'error', error: String(e?.stack ?? e).slice(0, 1500) }); }
  });
} else {   // ---- parent: the two phones ----
  const kid = r => { const c = fork(me, [r], { env: process.env, execArgv: [] }); const q = []; c.on('message', m => q.push(m)); return { c, next: async () => { for (let i = 0; i < 600 && !q.length; i++) await new Promise(r => setTimeout(r, 50)); return q.shift(); } }; };
  const A = kid('A'), B = kid('B'); let fail = 0; const t = (n, c) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fail++; };
  const a0 = await A.next(), b0 = await B.next(); t('both engines start (keys uploaded)', a0?.ok && b0?.ok);
  B.c.send({ do: 'sync' }); await B.next(); A.c.send({ do: 'sync' }); await A.next();
  const conv = process.env.CONV; t('a shared conversation is given (CONV)', !!conv);
  A.c.send({ do: 'seal', conv, peer: process.env.B_ID, text: 'hello from A' }); const s1 = await A.next();
  t('A seals a message (trust step shown and approved, never sent around)', s1?.step === 'sealed' && !!s1.enc);
  t('the sealed body carries no plain text', s1?.enc && !JSON.stringify(s1.enc).includes('hello from A'));
  B.c.send({ do: 'open', conv, id: 'm1', from: process.env.A_ID, enc: s1?.enc }); const o1 = await B.next();
  t('B opens it after its sync (room key arrived by to-device)', o1?.text === 'hello from A');
  B.c.send({ do: 'open', conv, id: 'm2', from: process.env.B_ID, enc: s1?.enc }); const o2 = await B.next();
  t('a message re-labelled as from someone else is refused (sender device check)', o2?.text == null);
  for (const x of [s1, o1, o2]) if (x?.step === 'error') console.log(x.error);
  A.c.kill(); B.c.kill(); process.exit(fail ? 1 : 0);
}
