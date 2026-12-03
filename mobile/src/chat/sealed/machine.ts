// #54 Sealed, step 2 (web): the audited Olm/Megolm engine (vodozemac via @matrix-org/matrix-sdk-crypto-wasm, Apache-2.0)
// talking to our own key directory (/e2ee/*, backend/app/routes_sealed.py). All cryptography happens here, on the device.
// This file only sets the machine up and keeps its keys and to-device messages flowing. Sending and reading sealed chat
// messages (encryptRoomEvent / decryptRoomEvent per conversation) is step 3. Native apps: step 4 (no WASM there).
// Off unless the server switch features.sealed is on AND this is the web build.
import { call } from '../../lib/api';
import { onLeave, same, scope } from '../../lib/accountScope';
import { decideMember, disk, dropOldStores, members, storeKey } from './keep';

type Sdk = typeof import('@matrix-org/matrix-sdk-crypto-wasm');
let sdk: Sdk | null = null;
let machine: any = null;
const lastSenderDevice = new Map<string, string>();
/** New members waiting for an answer: the id the warning carries -> chat and person. */
const asked = new Map<string, { conv: string; who: string }>();
let since = '';   // opaque server cursor (to-device id + device-list change id)
let sinceKey = '';  // review #318: kept across reloads, beside the key of the same store (keep.ts): they go together. Empty: the machine lives in memory only

/** The device id is this sign-in's session id (the `sid` claim), so revoking a session removes its keys server-side. */
export function deviceIdFromToken(token: string): string | null {
  try {
    const part = token.split('.')[1]; const json = JSON.parse(globalThis.atob(part.replace(/-/g, '+').replace(/_/g, '/')));
    return typeof json.sid === 'string' ? json.sid : null;
  } catch { return null; }
}

import { sealedSupported } from './supported'; export { sealedSupported };

/** The account changed while this was running: nothing more of it may go out (it would go out with the new account's sign-in). */
const still = (m: any) => { if (!m || m !== machine) throw new Error('You switched accounts. Nothing was sent.'); };
let starting: { id: string; p: Promise<boolean> } | null = null;

export function startSealed(userId: string, token: string): Promise<boolean> {
  const id = `${userId} ${deviceIdFromToken(token)}`; if (starting?.id === id) return starting.p;   // two chats opened at once, or a renewed token: one engine
  const mine = { id, p: start(userId, token).finally(() => { if (starting === mine) starting = null; }) }; starting = mine; return mine.p;
}
async function start(userId: string, token: string): Promise<boolean> {
  if (!sealedSupported()) return false;
  userId = userId.startsWith('@') ? userId : MX(userId);   // review #318: callers may pass the raw app user id
  const deviceId = deviceIdFromToken(token); if (!deviceId) return false;
  const mine = scope(), sd = sdk ?? (sdk = await import('@matrix-org/matrix-sdk-crypto-wasm'));
  await sd.initAsync();
  // One IndexedDB store per account + device, locked with a key of its own (keep.ts); keys never leave the browser except public halves.
  // Where there is no IndexedDB (the node tests, test/real/sealed2.mjs) the machine lives in memory.
  let m: any, from = '', fromKey = '';
  if (typeof (globalThis as any).indexedDB !== 'undefined') {
    await dropOldStores().catch(() => {});
    const key = await storeKey(disk, userId, deviceId), h = await sd.StoreHandle.openWithKey(`vl-sealed2-${userId}-${deviceId}`, key); key.fill(0);
    try { m = await sd.OlmMachine.initFromStore(new sd.UserId(userId), new sd.DeviceId(deviceId), h); } finally { h.free(); }
    fromKey = `${userId}|since|${deviceId}`; from = (await disk.get(fromKey).catch(() => '')) ?? '';
  } else m = await sd.OlmMachine.initialize(new sd.UserId(userId), new sd.DeviceId(deviceId));
  if (!same(mine)) { m.close(); return false; }
  stopSealed(); machine = m; since = from; sinceKey = fromKey;
  await pump();
  return m === machine;
}

/** Send whatever the machine wants sent (key upload/query/claim, to-device) and report each answer back to it. */
export async function pump(): Promise<number> {
  const m = machine; if (!m || !sdk) return 0;
  const T = sdk.RequestType; let n = 0;
  for (const r of await m.outgoingRequests()) {
    let res: unknown; still(m);
    switch (r.type) {
      case T.KeysUpload: res = await call('POST', '/e2ee/keys/upload', JSON.parse(r.body)); break;
      case T.KeysQuery: res = await call('POST', '/e2ee/keys/query', JSON.parse(r.body)); break;
      case T.KeysClaim: res = await call('POST', '/e2ee/keys/claim', JSON.parse(r.body)); break;
      case T.ToDevice: res = await call('PUT', `/e2ee/sendToDevice/${encodeURIComponent(r.event_type)}/${encodeURIComponent(r.txn_id)}`, JSON.parse(r.body)); break;
      default: continue;   // cross-signing upload arrives with the verification step (5); left queued, not faked
    }
    await m.markRequestAsSent(r.id, r.type, JSON.stringify(res)); n++;
  }
  return n;
}

/** Pull to-device messages and device-list changes from the server into the machine, then send what it produced. */
export async function syncSealed(): Promise<void> {
  const m = machine; if (!m || !sdk) return;
  const s = await call<{ next: string; to_device: unknown[]; device_lists: { changed: string[] }; one_time_key_counts: Record<string, number> }>('GET', `/e2ee/sync?since=${encodeURIComponent(since)}`);
  if (m !== machine) return;
  const changed = s.device_lists.changed.map(u => new sdk!.UserId(u));
  await m.receiveSyncChanges(JSON.stringify(s.to_device), new sdk.DeviceLists(changed, []), new Map(Object.entries(s.one_time_key_counts)), new Set());
  if (m !== machine) return;
  since = s.next;
  if (sinceKey) await disk.set(sinceKey, s.next).catch(() => {});   // not saved: the next start only gets the same messages again
  await pump();
}

/** Started for this account? (the chat screen starts it once per account) */
export const sealedReadyFor = (userId: string) => !!machine && machine.userId?.toString?.() === MX(userId);

/** Runs before another account becomes active: the old one's keys leave the memory, and the new one starts its own from the beginning. */
export function stopSealed() { const m = machine; machine = null; since = ''; sinceKey = ''; lastSenderDevice.clear(); asked.clear(); m?.close?.(); }
onLeave(() => { starting = null; stopSealed(); });

const MX = (uid: string) => `@${uid}:vibeloop`;
const roomOf = (convId: string) => new sdk!.RoomId(`!${convId}:vibeloop`);

/** Megolm keys rotate every 100 messages or 7 days (docs/HUSH_SEALED_E2EE_PLAN.md step 2).
 *  Review #293 HIGH: room keys go ONLY to devices this user has trusted. Without this, anyone who could add a device
 *  to an account on the server would silently receive every room key. */
function settings() {
  const s = new sdk!.EncryptionSettings();
  s.sharingStrategy = sdk!.CollectStrategy.deviceBasedStrategy(true, false);
  s.rotationPeriodMessages = BigInt(100);
  s.rotationPeriod = BigInt(7 * 24 * 3600) * BigInt(1_000_000);   // microseconds
  return s;
}

/** Encrypt one chat message for everyone in the conversation (their devices get the room key over Olm first).
 *  Returns the m.room.encrypted content to send as `sealed` on POST /conv/{id}/messages. */
// ---------- trust on first use + new-device warning (review #293/#318 HIGH) ----------
// The first time this device sees a person, their current devices are trusted (TOFU). Any device that appears LATER
// is untrusted until the user approves it on the "new device" warning, so a device the server (or anyone with database
// access) adds never receives room keys silently. A changed key on a known device id is refused by the engine itself.
const SEEN = (m: any) => `vl-sealed-seen-${m?.userId?.toString?.() ?? ''}`;
const seenUsers = (m: any): Set<string> => { try { return new Set(JSON.parse(globalThis.localStorage?.getItem(SEEN(m)) ?? '[]')); } catch { return new Set(); } };
const rememberUsers = (m: any, ids: string[]) => { const s = seenUsers(m); ids.forEach(i => s.add(i)); globalThis.localStorage?.setItem(SEEN(m), JSON.stringify([...s])); };

export type PendingDevice = { userId: string; deviceId: string; name?: string; key?: string; /** not a device: this person was added to the chat */ joined?: boolean };

/** Trust first-seen people's devices; return every device that appeared later and still needs the user's approval. */
export async function checkTrust(memberIds: string[]): Promise<PendingDevice[]> {
  const m = machine; if (!m || !sdk) return [];
  const seen = seenUsers(m); const firstTime: string[] = []; const pending: PendingDevice[] = [];
  for (const id of memberIds.map(MX)) {
    const devs = (await m.getUserDevices(new sdk.UserId(id))).devices();
    // Review LOW: "seen" also comes from the engine's own store (IndexedDB) — any device we ever trusted or blocked —
    // so clearing only localStorage can't silently re-trust everyone.
    if (devs.some((d: any) => d.localTrustState === sdk!.LocalTrust.Verified || d.isBlacklisted())) seen.add(id);
    for (const d of devs) {
      if (d.isBlacklisted() || d.localTrustState === sdk.LocalTrust.Verified) continue;
      if (!seen.has(id)) await d.setLocalTrust(sdk.LocalTrust.Verified);
      else pending.push({ userId: id, deviceId: d.deviceId.toString(), name: d.displayName, key: d.ed25519Key?.toBase64?.() });
    }
    if (!seen.has(id)) firstTime.push(id);
  }
  if (firstTime.length) rememberUsers(m, firstTime);
  return pending;
}

/** R23 step 4: each member's current device ids (for keyPins.groupDeviceLines). Fresh UserIds per call (wasm-bindgen moves them). */
export async function deviceSnapshot(memberIds: string[]): Promise<Record<string, string[]>> {
  if (!machine || !sdk) return {};
  const out: Record<string, string[]> = {};
  for (const id of memberIds) out[id] = ((await machine.getUserDevices(new sdk.UserId(MX(id)))).devices() as any[]).map(d => d.deviceId.toString()).sort();
  return out;
}

/** The user looked at the warning and approves (true) or blocks (false) a new device. */
export async function decideDevice(userId: string, deviceId: string, approve: boolean): Promise<void> {
  const m = machine; if (!m || !sdk) return;
  const a = asked.get(deviceId); if (a) { await decideMember(disk, m.userId.toString(), a.conv, a.who, approve); asked.delete(deviceId); return; }
  const d = await m.getDevice(new sdk.UserId(userId), new sdk.DeviceId(deviceId));
  if (d) await d.setLocalTrust(approve ? sdk.LocalTrust.Verified : sdk.LocalTrust.BlackListed);
}

/** Review LOW: a short safety number per device for "compare with your friend in person" (ed25519 key, grouped). */
export async function fingerprints(userId: string): Promise<{ deviceId: string; name?: string; trusted: boolean; code: string }[]> {
  if (!machine || !sdk) return [];
  const id = userId.startsWith('@') ? userId : MX(userId);
  return (await machine.getUserDevices(new sdk.UserId(id))).devices().map((d: any) => ({
    deviceId: d.deviceId.toString(), name: d.displayName, trusted: d.localTrustState === sdk!.LocalTrust.Verified,
    code: (d.ed25519Key?.toBase64?.() ?? '').replace(/[^A-Za-z0-9]/g, '').slice(0, 24).match(/.{1,4}/g)?.join(' ') ?? '' }));
}

export class NewDeviceError extends Error { constructor(public devices: PendingDevice[]) { super(devices.some(d => d.joined) ? 'Someone was added to this chat. Check who before sending.' : 'Someone in this chat has a new device. Check it before sending.'); } }

export async function sealMessage(convId: string, memberIds: string[], text: string): Promise<Record<string, unknown>> {
  const m = machine; if (!m || !sdk) throw new Error('Sealed is not ready on this device');
  // wasm-bindgen MOVES the UserId objects passed in a call (found by test/real/sealed2.mjs: the 2nd call threw "array contains a value
  // of the wrong type"), so every call gets its own fresh list.
  const users = () => memberIds.map(u => new sdk!.UserId(MX(u)));
  await m.updateTrackedUsers(users()); await pump(); still(m);   // checkTrust below trusts devices on the account that is active
  const pending = await checkTrust(memberIds);
  if (pending.length) throw new NewDeviceError(pending);   // the chat screen shows the warning; never send around it
  const claim = await m.getMissingSessions(users());
  still(m); if (claim) await m.markRequestAsSent(claim.id, claim.type, JSON.stringify(await call('POST', '/e2ee/keys/claim', JSON.parse(claim.body))));
  for (const r of await m.shareRoomKey(roomOf(convId), users(), settings())) {
    still(m); const res = await call('PUT', `/e2ee/sendToDevice/${encodeURIComponent(r.event_type)}/${encodeURIComponent(r.txn_id)}`, JSON.parse(r.body));
    await m.markRequestAsSent(r.id, r.type, JSON.stringify(res));
  }
  const out = await m.encryptRoomEvent(roomOf(convId), 'm.room.message', JSON.stringify({ msgtype: 'm.text', body: text })); still(m);
  return JSON.parse(out);
}

/** Seal for a conversation using its CURRENT members as the server lists them (GET /conv), never a list the caller kept.
 *  A removed member is gone from that list, so the engine starts a new group session for the next message (R23 step 2). */
export async function sealToConv(convId: string, myId: string, text: string): Promise<Record<string, unknown>> {
  const m = machine; if (!m) throw new Error('Sealed is not ready on this device');
  const convs = await call<{ id: string; members: (string | { id: string; name?: string })[] }[]>('GET', '/conv'); still(m);
  const c = (Array.isArray(convs) ? convs : []).find(x => x.id === convId); if (!c) throw new Error('This chat is no longer yours');
  const ids = c.members.map(m => (typeof m === 'string' ? m : m?.id)).filter((m): m is string => !!m && m !== myId);
  // R90 fault 1: somebody the server added since gets no keys before the person said yes. Said no: the others get the message, they don't.
  const { ok, ask } = await members(disk, m.userId.toString(), convId, ids); still(m);
  if (ask.length) throw new NewDeviceError(ask.map(who => { const deviceId = `joined ${globalThis.crypto.randomUUID()}`; asked.set(deviceId, { conv: convId, who });
    const x = c.members.find(y => typeof y !== 'string' && y?.id === who); return { userId: MX(who), deviceId, name: typeof x === 'object' ? x.name : undefined, joined: true }; }));
  if (!ok.length) throw new Error('Nobody in this chat may read this. Nothing was sent.');
  return sealMessage(convId, ok, text);
}

/** Decrypt a received v3 message. Returns null (shown as "Waiting for this message's key") when the key hasn't arrived yet. */
/** Like openMessage, plus whether the sending device is one this user hasn't approved yet (review LOW): the chat shows
 *  an "unverified device" mark on those messages. */
export async function openMessageInfo(convId: string, msg: Parameters<typeof openMessage>[1], synced = false): Promise<{ text: string; unverified: boolean } | null> {
  const m = machine, text = await openMessage(convId, msg, synced); if (text == null || !m || m !== machine || !sdk) return null;
  const last = lastSenderDevice.get(msg.id);
  const dev = last ? await m.getDevice(new sdk.UserId(MX(msg.senderId)), new sdk.DeviceId(last)) : null;
  return { text, unverified: !dev || dev.localTrustState !== sdk.LocalTrust.Verified };
}

export async function openMessage(convId: string, msg: { id: string; senderId: string; at: number; enc: { v: number; megolm: Record<string, unknown> } }, synced = false): Promise<string | null> {
  const m = machine; if (!m || !sdk || msg.enc?.v !== 3) return null;
  if (!synced) await syncSealed().catch(() => {});   // no connection: the keys that are here may do
  if (m !== machine) return null;
  const ev = { type: 'm.room.encrypted', event_id: '$' + msg.id, sender: MX(msg.senderId), origin_server_ts: msg.at, room_id: roomOf(convId).toString(), content: msg.enc.megolm };
  try {
    const d = await m.decryptRoomEvent(JSON.stringify(ev), roomOf(convId), new sdk.DecryptionSettings(sdk.TrustRequirement.Untrusted));
    // Review MEDIUM: d.sender just echoes what we passed in. Check the Olm key that actually sent the room key belongs to
    // a known device of the claimed sender, so one member can't post messages "as" another.
    const devName = d.senderDevice?.toString(); if (!devName) return null;
    // wasm-bindgen moves the ids passed in, so each call gets fresh ones (see sealMessage).
    const getDev = () => m.getDevice(new sdk!.UserId(MX(msg.senderId)), new sdk!.DeviceId(devName));
    let dev = await getDev();
    if (!dev) { await m.updateTrackedUsers([new sdk.UserId(MX(msg.senderId))]); await pump(); dev = await getDev(); }
    if (!dev || dev.isBlacklisted() || dev.curve25519Key?.toBase64?.() !== d.senderCurve25519Key) return null;
    if (m !== machine) return null; lastSenderDevice.set(msg.id, devName);
    const body = JSON.parse(d.event)?.content?.body;
    return typeof body === 'string' ? body : null;
  } catch (e) { if ((globalThis as any).process?.env?.SEALED_DEBUG) console.error('openMessage', e); return null; }
}
