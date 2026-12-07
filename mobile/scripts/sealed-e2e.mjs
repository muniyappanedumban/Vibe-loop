// #54 Sealed: end-to-end check that two real vodozemac/matrix-sdk-crypto machines can set up an Olm session, share a
// Megolm room key and decrypt a message, using ONLY our key directory (/e2ee/*). The server sees only ciphertext.
// Usage (from mobile/): API=http://127.0.0.1:8791 node scripts/sealed-e2e.mjs   (backend in dev mode, demo seed)
import * as sdk from '@matrix-org/matrix-sdk-crypto-wasm';
const API = process.env.API || 'http://127.0.0.1:8791', PW = process.env.SEED_PASSWORD ?? (() => { throw new Error('Set SEED_PASSWORD'); })();
const mx = id => `@${id}:vibeloop`;
async function http(tok, method, path, body) {
  const r = await fetch(API + path, { method, headers: { 'content-type': 'application/json', ...(tok ? { authorization: `Bearer ${tok}` } : {}) }, body: body ? JSON.stringify(body) : undefined });
  const t = await r.text(); if (!r.ok) throw new Error(`${method} ${path} -> ${r.status} ${t}`); return t ? JSON.parse(t) : {};
}
async function login(email) {
  const r = await http(null, 'POST', '/auth/login', { email, password: PW });
  const sid = JSON.parse(Buffer.from(r.token.split('.')[1], 'base64url')).sid;
  return { tok: r.token, uid: r.user.id, sid };
}
async function pump(m, tok) {
  const T = sdk.RequestType;
  for (const r of await m.outgoingRequests()) {
    const b = JSON.parse(r.body); let res;
    if (r.type === T.KeysUpload) res = await http(tok, 'POST', '/e2ee/keys/upload', b);
    else if (r.type === T.KeysQuery) res = await http(tok, 'POST', '/e2ee/keys/query', b);
    else if (r.type === T.KeysClaim) res = await http(tok, 'POST', '/e2ee/keys/claim', b);
    else if (r.type === T.ToDevice) res = await http(tok, 'PUT', `/e2ee/sendToDevice/${encodeURIComponent(r.event_type)}/${encodeURIComponent(r.txn_id)}`, b);
    else continue;
    await m.markRequestAsSent(r.id, r.type, JSON.stringify(res));
  }
}
async function sync(m, tok, st) {
  const s = await http(tok, 'GET', `/e2ee/sync?since=${st.since}`);
  await m.receiveSyncChanges(JSON.stringify(s.to_device), new sdk.DeviceLists(s.device_lists.changed.map(u => new sdk.UserId(u)), []),
    new Map(Object.entries(s.one_time_key_counts)), new Set());
  st.since = s.next; return s.to_device.length;
}

await sdk.initAsync();
const A = await login('riya@vibeloop.app'), B = await login('admin@vibeloop.app');
await http(B.tok, 'PUT', '/admin/config/base', { features: { sealed: true } });
const conv = await http(A.tok, 'POST', '/conv', { members: [B.uid], group: false });
const room = new sdk.RoomId(`!${conv.id}:vibeloop`);
const ma = await sdk.OlmMachine.initialize(new sdk.UserId(mx(A.uid)), new sdk.DeviceId(A.sid));
const mb = await sdk.OlmMachine.initialize(new sdk.UserId(mx(B.uid)), new sdk.DeviceId(B.sid));
await pump(ma, A.tok); await pump(mb, B.tok);                                      // both upload identity + one-time keys
await ma.updateTrackedUsers([new sdk.UserId(mx(B.uid))]); await pump(ma, A.tok);   // A learns B's devices
const claim = await ma.getMissingSessions([new sdk.UserId(mx(B.uid))]);
if (claim) await ma.markRequestAsSent(claim.id, claim.type, JSON.stringify(await http(A.tok, 'POST', '/e2ee/keys/claim', JSON.parse(claim.body))));
// Review fix: room keys go only to TRUSTED devices (the app trusts a person's devices the first time it sees them).
const strict = () => { const s = new sdk.EncryptionSettings(); s.sharingStrategy = sdk.CollectStrategy.deviceBasedStrategy(true, false); return s; };
const untrustedShare = await ma.shareRoomKey(room, [new sdk.UserId(mx(B.uid))], strict());
// An untrusted device may get an m.room_key.withheld notice, but never an encrypted room key (m.room.encrypted).
const withheldFromUntrusted = untrustedShare.every(r => r.event_type !== 'm.room.encrypted' || !JSON.stringify(JSON.parse(r.body).messages ?? {}).includes(B.sid));
const untrustedTypes = untrustedShare.map(r => r.event_type);
for (const d of (await ma.getUserDevices(new sdk.UserId(mx(B.uid)))).devices()) await d.setLocalTrust(sdk.LocalTrust.Verified);   // TOFU
for (const r of await ma.shareRoomKey(room, [new sdk.UserId(mx(B.uid))], strict())) {
  const res = await http(A.tok, 'PUT', `/e2ee/sendToDevice/${encodeURIComponent(r.event_type)}/${encodeURIComponent(r.txn_id)}`, JSON.parse(r.body));
  await ma.markRequestAsSent(r.id, r.type, JSON.stringify(res));
}
const content = await ma.encryptRoomEvent(room, 'm.room.message', JSON.stringify({ msgtype: 'm.text', body: 'Vanakkam from Sealed' }));
const got = await sync(mb, B.tok, { since: 0 });                                   // B receives the room key over Olm
const ev = { type: 'm.room.encrypted', event_id: '$t1', sender: mx(A.uid), origin_server_ts: Date.now(), room_id: room.toString(), content: JSON.parse(content) };
const dec = await mb.decryptRoomEvent(JSON.stringify(ev), room, new sdk.DecryptionSettings(sdk.TrustRequirement.Untrusted));
const body = JSON.parse(dec.event).content.body;
// Review: the sender check the app uses — the room key's Olm sender key must match a device of the CLAIMED sender.
await mb.updateTrackedUsers([new sdk.UserId(mx(A.uid))]); await pump(mb, B.tok);   // B learns A's devices (the app does this before checking)
const senderOk = async (claimed, d) => { const dv = d.senderDevice && await mb.getDevice(new sdk.UserId(mx(claimed)), d.senderDevice); const k = dv?.curve25519Key?.toBase64?.() ?? dv?.curve25519Key; if (process.env.DEBUG) console.error({ dev: d.senderDevice?.toString(), k, s: d.senderCurve25519Key }); return !!dv && k === d.senderCurve25519Key; };
const realSenderOk = await senderOk(A.uid, dec);
const spoofEv = { ...ev, event_id: '$spoof', sender: mx(B.uid) };   // same ciphertext, pretending B wrote it
let spoofRejected = true; try { spoofRejected = !(await senderOk(B.uid, await mb.decryptRoomEvent(JSON.stringify(spoofEv), room, new sdk.DecryptionSettings(sdk.TrustRequirement.Untrusted)))); } catch { spoofRejected = true; }
const hidden = !content.includes('Vanakkam');
// Step 3: the same through the real chat API (POST /conv/{id}/messages with `sealed`, then B reads it back).
const c2 = await ma.encryptRoomEvent(room, 'm.room.message', JSON.stringify({ msgtype: 'm.text', body: 'Second sealed message' }));
const sent = await http(A.tok, 'POST', `/conv/${conv.id}/messages`, { sealed: JSON.parse(c2) });
const listed = await http(B.tok, 'GET', `/conv/${conv.id}/messages`);
const row = (Array.isArray(listed) ? listed : listed.messages).find(x => x.id === sent.id);
const ev2 = { type: 'm.room.encrypted', event_id: '$' + row.id, sender: mx(A.uid), origin_server_ts: row.at, room_id: room.toString(), content: row.enc.megolm };
const body2 = JSON.parse((await mb.decryptRoomEvent(JSON.stringify(ev2), room, new sdk.DecryptionSettings(sdk.TrustRequirement.Untrusted))).event).content.body;
const serverSawText = JSON.stringify(row).includes('Second sealed');
console.log(JSON.stringify({ withheldFromUntrusted, untrustedTypes, realSenderOk, spoofRejected, toDeviceReceived: got, decrypted: body, ciphertextHidesText: hidden, algorithm: JSON.parse(content).algorithm,
  viaChatApi: body2, serverRowContainsText: serverSawText }));
process.exit(withheldFromUntrusted && realSenderOk && spoofRejected && body === 'Vanakkam from Sealed' && hidden && body2 === 'Second sealed message' && !serverSawText ? 0 : 1);
