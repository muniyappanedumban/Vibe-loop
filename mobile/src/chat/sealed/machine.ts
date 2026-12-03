// #54 Sealed, step 2 (web): the audited Olm/Megolm engine (vodozemac via @matrix-org/matrix-sdk-crypto-wasm, Apache-2.0)
// talking to our own key directory (/e2ee/*, backend/app/routes_sealed.py). All cryptography happens here, on the device.
// This file only sets the machine up and keeps its keys and to-device messages flowing. Sending and reading sealed chat
// messages (encryptRoomEvent / decryptRoomEvent per conversation) is step 3. Native apps: step 4 (no WASM there).
// Off unless the server switch features.sealed is on AND this is the web build.
import { Platform } from 'react-native';
import { call } from '../../lib/api';

type Sdk = typeof import('@matrix-org/matrix-sdk-crypto-wasm');
let sdk: Sdk | null = null;
let machine: any = null;
let since = '';   // opaque server cursor (to-device id + device-list change id)
let sinceKey = '';  // review #318: kept across reloads (per account + device) so a reload doesn't replay or miss to-device messages
const ls = () => (typeof globalThis !== 'undefined' ? (globalThis as any).localStorage : undefined);

/** The device id is this sign-in's session id (the `sid` claim), so revoking a session removes its keys server-side. */
export function deviceIdFromToken(token: string): string | null {
  try {
    const part = token.split('.')[1]; const json = JSON.parse(globalThis.atob(part.replace(/-/g, '+').replace(/_/g, '/')));
    return typeof json.sid === 'string' ? json.sid : null;
  } catch { return null; }
}

import { sealedSupported } from './supported'; export { sealedSupported };

export async function startSealed(userId: string, token: string): Promise<boolean> {
  if (!sealedSupported()) return false;
  userId = userId.startsWith('@') ? userId : MX(userId);   // review #318: callers may pass the raw app user id
  const deviceId = deviceIdFromToken(token); if (!deviceId) return false;
  sdk = sdk ?? await import('@matrix-org/matrix-sdk-crypto-wasm');
  await sdk.initAsync();
  // One IndexedDB store per account + device; keys never leave the browser except public halves.
  // Browsers keep the keys in IndexedDB; where there is none (the node two-device test, test/real/sealed2.mjs) the machine lives in memory.
  const store = typeof (globalThis as any).indexedDB !== 'undefined' ? `vl-sealed-${userId}-${deviceId}` : undefined;
  machine = await sdk.OlmMachine.initialize(new sdk.UserId(userId), new sdk.DeviceId(deviceId), store);
  sinceKey = `vl-sealed-since-${userId}-${deviceId}`; try { since = ls()?.getItem(sinceKey) ?? ''; } catch { since = ''; }
  await pump();
  return true;
}

/** Send whatever the machine wants sent (key upload/query/claim, to-device) and report each answer back to it. */
export async function pump(): Promise<number> {
  if (!machine || !sdk) return 0;
  const T = sdk.RequestType; let n = 0;
  for (const r of await machine.outgoingRequests()) {
    let res: unknown;
    switch (r.type) {
      case T.KeysUpload: res = await call('POST', '/e2ee/keys/upload', JSON.parse(r.body)); break;
      case T.KeysQuery: res = await call('POST', '/e2ee/keys/query', JSON.parse(r.body)); break;
      case T.KeysClaim: res = await call('POST', '/e2ee/keys/claim', JSON.parse(r.body)); break;
      case T.ToDevice: res = await call('PUT', `/e2ee/sendToDevice/${encodeURIComponent(r.event_type)}/${encodeURIComponent(r.txn_id)}`, JSON.parse(r.body)); break;
      default: continue;   // cross-signing upload arrives with the verification step (5); left queued, not faked
    }
    await machine.markRequestAsSent(r.id, r.type, JSON.stringify(res)); n++;
  }
  return n;
}

/** Pull to-device messages and device-list changes from the server into the machine, then send what it produced. */
export async function syncSealed(): Promise<void> {
  if (!machine || !sdk) return;
  const s = await call<{ next: string; to_device: unknown[]; device_lists: { changed: string[] }; one_time_key_counts: Record<string, number> }>('GET', `/e2ee/sync?since=${encodeURIComponent(since)}`);
  const changed = s.device_lists.changed.map(u => new sdk!.UserId(u));
  await machine.receiveSyncChanges(JSON.stringify(s.to_device), new sdk.DeviceLists(changed, []), new Map(Object.entries(s.one_time_key_counts)), new Set());
  since = s.next; try { if (sinceKey) ls()?.setItem(sinceKey, since); } catch {}
  await pump();
}

/** Started for this account? (the chat screen starts it once per account) */
export const sealedReadyFor = (userId: string) => !!machine && machine.userId?.toString?.() === MX(userId);

export function stopSealed() { machine?.close?.(); machine = null; since = ''; }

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
const SEEN = () => `vl-sealed-seen-${machine?.userId?.toString?.() ?? ''}`;
const seenUsers = (): Set<string> => { try { return new Set(JSON.parse(globalThis.localStorage?.getItem(SEEN()) ?? '[]')); } catch { return new Set(); } };
const rememberUsers = (ids: string[]) => { const s = seenUsers(); ids.forEach(i => s.add(i)); globalThis.localStorage?.setItem(SEEN(), JSON.stringify([...s])); };

export type PendingDevice = { userId: string; deviceId: string; name?: string; key?: string };

/** Trust first-seen people's devices; return every device that appeared later and still needs the user's approval. */
export async function checkTrust(memberIds: string[]): Promise<PendingDevice[]> {
  if (!machine || !sdk) return [];
  const seen = seenUsers(); const firstTime: string[] = []; const pending: PendingDevice[] = [];
  for (const id of memberIds.map(MX)) {
    const devs = (await machine.getUserDevices(new sdk.UserId(id))).devices();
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
  if (firstTime.length) rememberUsers(firstTime);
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
  if (!machine || !sdk) return;
  const d = await machine.getDevice(new sdk.UserId(userId), new sdk.DeviceId(deviceId));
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

export class NewDeviceError extends Error { constructor(public devices: PendingDevice[]) { super('Someone in this chat has a new device. Check it before sending.'); } }

export async function sealMessage(convId: string, memberIds: string[], text: string): Promise<Record<string, unknown>> {
  if (!machine || !sdk) throw new Error('Sealed is not ready on this device');
  // wasm-bindgen MOVES the UserId objects passed in a call (found by test/real/sealed2.mjs: the 2nd call threw "array contains a value
  // of the wrong type"), so every call gets its own fresh list.
  const users = () => memberIds.map(u => new sdk!.UserId(MX(u)));
  await machine.updateTrackedUsers(users()); await pump();
  const pending = await checkTrust(memberIds);
  if (pending.length) throw new NewDeviceError(pending);   // the chat screen shows the warning; never send around it
  const claim = await machine.getMissingSessions(users());
  if (claim) await machine.markRequestAsSent(claim.id, claim.type, JSON.stringify(await call('POST', '/e2ee/keys/claim', JSON.parse(claim.body))));
  for (const r of await machine.shareRoomKey(roomOf(convId), users(), settings())) {
    const res = await call('PUT', `/e2ee/sendToDevice/${encodeURIComponent(r.event_type)}/${encodeURIComponent(r.txn_id)}`, JSON.parse(r.body));
    await machine.markRequestAsSent(r.id, r.type, JSON.stringify(res));
  }
  return JSON.parse(await machine.encryptRoomEvent(roomOf(convId), 'm.room.message', JSON.stringify({ msgtype: 'm.text', body: text })));
}

/** Seal for a conversation using its CURRENT members as the server lists them (GET /conv), never a list the caller kept.
 *  A removed member is gone from that list, so the engine starts a new group session for the next message (R23 step 2). */
export async function sealToConv(convId: string, myId: string, text: string): Promise<Record<string, unknown>> {
  const convs = await call<{ id: string; members: (string | { id: string })[] }[]>('GET', '/conv');
  const c = (Array.isArray(convs) ? convs : []).find(x => x.id === convId); if (!c) throw new Error('This chat is no longer yours');
  const ids = c.members.map(m => (typeof m === 'string' ? m : m?.id)).filter((m): m is string => !!m && m !== myId);
  return sealMessage(convId, ids, text);
}

/** Decrypt a received v3 message. Returns null (shown as "Waiting for this message's key") when the key hasn't arrived yet. */
/** Like openMessage, plus whether the sending device is one this user hasn't approved yet (review LOW): the chat shows
 *  an "unverified device" mark on those messages. */
export async function openMessageInfo(convId: string, msg: Parameters<typeof openMessage>[1]): Promise<{ text: string; unverified: boolean } | null> {
  const text = await openMessage(convId, msg); if (text == null || !machine || !sdk) return null;
  const last = lastSenderDevice.get(msg.id);
  const dev = last ? await machine.getDevice(new sdk.UserId(MX(msg.senderId)), new sdk.DeviceId(last)) : null;
  return { text, unverified: !dev || dev.localTrustState !== sdk.LocalTrust.Verified };
}
const lastSenderDevice = new Map<string, string>();

export async function openMessage(convId: string, msg: { id: string; senderId: string; at: number; enc: { v: number; megolm: Record<string, unknown> } }): Promise<string | null> {
  if (!machine || !sdk || msg.enc?.v !== 3) return null;
  await syncSealed();
  const ev = { type: 'm.room.encrypted', event_id: '$' + msg.id, sender: MX(msg.senderId), origin_server_ts: msg.at, room_id: roomOf(convId).toString(), content: msg.enc.megolm };
  try {
    const d = await machine.decryptRoomEvent(JSON.stringify(ev), roomOf(convId), new sdk.DecryptionSettings(sdk.TrustRequirement.Untrusted));
    // Review MEDIUM: d.sender just echoes what we passed in. Check the Olm key that actually sent the room key belongs to
    // a known device of the claimed sender, so one member can't post messages "as" another.
    const devName = d.senderDevice?.toString(); if (!devName) return null;
    // wasm-bindgen moves the ids passed in, so each call gets fresh ones (see sealMessage).
    const getDev = () => machine.getDevice(new sdk!.UserId(MX(msg.senderId)), new sdk!.DeviceId(devName));
    let dev = await getDev();
    if (!dev) { await machine.updateTrackedUsers([new sdk.UserId(MX(msg.senderId))]); await pump(); dev = await getDev(); }
    if (!dev || dev.isBlacklisted() || dev.curve25519Key?.toBase64?.() !== d.senderCurve25519Key) return null;
    lastSenderDevice.set(msg.id, devName);
    const body = JSON.parse(d.event)?.content?.body;
    return typeof body === 'string' ? body : null;
  } catch (e) { if ((globalThis as any).process?.env?.SEALED_DEBUG) console.error('openMessage', e); return null; }
}
