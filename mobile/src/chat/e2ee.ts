// End-to-end encryption for 1:1 Hush text: NaCl box (X25519 + XSalsa20-Poly1305) via tweetnacl.
// Private key never leaves the device (SecureStore). The server only stores public keys and ciphertext.
// Honest scope: per-message box encryption to every published device key, no forward secrecy yet (Signal double-ratchet is the upgrade path); groups not yet.
import nacl from 'tweetnacl';
import { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } from 'tweetnacl-util';
import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { call, loadDeviceId, useSession } from '../lib/api';
import { noteNoSign, skipSign } from '../lib/signSkip';
import { kept } from '../lib/keptPlain';
import { feature, useConfig, t as $t } from '../lib/config';
import { asker, KEY_CHANGED, OWN_NEW } from './sealGate';
import { pairDigits, pinDiff } from './keyPins';
import { wrap as wrapKey, unwrap as unwrapKey } from './keyWrap';
import { frank, unfrank } from './frankCore';
import { openEnvelope } from './sealedSenderCore';
import { disk as keepDisk } from './sealed/keep';
import { onLeave, same, scope } from '../lib/accountScope';

const KEY = (id: string) => `vibeloop.e2ee.${id.replace(/[^\w.-]/g, '_')}`;
// L1513: in the browser the stored key pair is wrapped by a non-extractable browser key (keyWrap.ts, features.webKeyWrap OFF for new saves; a wrapped one is always read)
// If a wrapped key can't be opened (the browser's storage was cleared), a new pair is made, as after clearing localStorage before: contacts then get
// the existing "security code changed" notice (keyPins.senderState 'changed', R162), so nobody is silently switched to a new key.
const wrapOn = () => useConfig.getState().cfg.features?.webKeyWrap === true;
const store = {
  get: async (k: string) => (Platform.OS === 'web' ? unwrapKey(keepDisk, globalThis.localStorage?.getItem(k) ?? null) : SecureStore.getItemAsync(k)),
  set: async (k: string, v: string) => (Platform.OS === 'web' ? globalThis.localStorage?.setItem(k, await wrapKey(keepDisk, v, wrapOn())) : SecureStore.setItemAsync(k, v)),
};
const dir = new Map<string, { keys: string[]; seal: string[]; at: number }>();   // seal: without phones that were signed out from another one (their earlier messages are still checked)
let mine: nacl.BoxKeyPair | null = null;   // the ACTIVE account's: emptied before another one is active, or its messages would be sealed with this key
let signer: nacl.SignKeyPair | null = null; let myDevice: string | null = null; let signing: Promise<void> | null = null;   // R164 device check: this device's Ed25519 pair (kept beside the box key) and its id on the server
onLeave(() => { mine = null; signer = null; myDevice = null; signing = null; dir.clear(); });
const checkOn = () => useConfig.getState().cfg.features.e2eeDeviceCheck === true;   // ON only when the server says so: an older server sends no such key
const still = (s: ReturnType<typeof scope>) => { if (!same(s)) throw new Error('You switched accounts'); };
/** v1: one box to one device (legacy). v2: one box per recipient device key (peer's devices + the sender's own). */
export type Enc = { v: number; nonce: string; box?: string; boxes?: Record<string, string>; senderKey: string; fc?: string; ft?: string };   // fc/ft: L1531 franking (frankCore.ts)

/** Under this phone's own id, the one its sign-in has: the server encrypts a chat only when every signed-in device has a key here (backend e2ee_ready.py). Tried again if it fails. */
async function publish(at: ReturnType<typeof scope>, publicKey: string, tries = 0): Promise<void> {
  const deviceId = await loadDeviceId(); if (!same(at)) return;
  try { await call('PUT', '/keys', { publicKey, deviceId }); } catch (e: any) {
    // owner 21 Dec (via vl1): at the device limit the key was refused in silence and sealed chats could not start here. Say it, once, with the way out.
    if (e?.status === 409) { const { flash } = await import('../lib/flash'); const { goTo } = await import('../lib/guard');
      const mx = String(e?.message ?? '').match(/\d+/)?.[0] ?? '5';      // the limit is the admin's value; the server's words carry it
      flash($t('app.chat.e2ee.device_limit', 'This account is on its {n}-device limit; remove one in Settings → Devices').replace('{n}', mx), 'err', () => goTo('Devices'), $t('app.chat.e2ee.devices', 'Devices')); return; }
    if (tries < 5) setTimeout(() => { publish(at, publicKey, tries + 1); }, 15_000 * 2 ** tries); }
}
/** Create (once) and publish this device's public key. */
export async function ensureKeys() {
  const id = useSession.getState().activeId; if (!id || !feature('e2ee')) return null;
  const at = scope(); const raw = await store.get(KEY(id)); let pair: nacl.BoxKeyPair;
  let j: any = raw ? JSON.parse(raw) : null;
  if (j) pair = { publicKey: decodeBase64(j.pk), secretKey: decodeBase64(j.sk) };
  else { pair = nacl.box.keyPair(); j = { pk: encodeBase64(pair.publicKey), sk: encodeBase64(pair.secretKey) }; await store.set(KEY(id), JSON.stringify(j)); }
  if (!same(at)) return null;
  if (checkOn()) {      // R164: the signing pair lives in the same stored entry as the box pair, made once
    if (!j.ssk) { const sp = nacl.sign.keyPair(); j = { ...j, spk: encodeBase64(sp.publicKey), ssk: encodeBase64(sp.secretKey) }; await store.set(KEY(id), JSON.stringify(j)); if (!same(at)) return null; }
    signer = { publicKey: decodeBase64(j.spk), secretKey: decodeBase64(j.ssk) };
    // a sign-in without a device id is asked once, not on every start (lib/signSkip.ts)
    signing = (await skipSign(kept, id)) ? Promise.resolve() : call<{ deviceId: string }>('PUT', '/keys/sign', { signKey: j.spk }).then(r => { if (same(at)) myDevice = r.deviceId; }).catch(e => { void noteNoSign(kept, id, e); });
    if (!same(at)) return null;
  }
  mine = pair;
  publish(at, encodeBase64(pair.publicKey)).catch(() => {});
  return encodeBase64(mine.publicKey);
}

// Key directory: every device key a user has published, refetched after a short TTL so new devices / reinstalls show up.
// Trust-on-first-use pinning: every key ever seen for a user is remembered on this device. A new key is reported
// (keyChanged) instead of silently trusted, and older messages from a since-rotated key still verify.
const TTL = 5 * 60_000;
const PIN = (userId: string) => `${KEY(useSession.getState().activeId ?? 'anon')}.pins.${userId.replace(/[^\w.-]/g, '_')}`;
async function pinned(userId: string): Promise<string[]> { try { return JSON.parse((await store.get(PIN(userId))) ?? '[]'); } catch { return []; } }
async function deviceKeys(userId: string, fresh = false): Promise<{ keys: string[]; seal: string[]; changed: boolean }> {
  const hit = dir.get(userId);
  if (hit && !fresh && Date.now() - hit.at < TTL) return { keys: hit.keys, seal: hit.seal, changed: false };
  const at = scope(); const r = await call<any>('GET', `/users/${userId}/keys`);
  const list: any[] = Array.isArray(r) ? r : r?.keys ?? (r?.publicKey ? [r] : []);
  const good = (l: any[]) => [...new Set(l.map(k => k?.publicKey).filter((k): k is string => typeof k === 'string' && k.length === 44))];
  const keys = good(list), seal = good(list.filter(k => !String(k?.deviceId ?? '').startsWith('out-') && (!checkOn() || k?.trusted === true)));   // R164: only confirmed devices are sealed to
  const pins = await pinned(userId); still(at); const { fresh: fresh_, changed } = pinDiff(pins, keys);
  if (fresh_.length) await store.set(PIN(userId), JSON.stringify([...pins, ...fresh_]));
  still(at);
  dir.set(userId, { keys, seal, at: Date.now() });
  return { keys, seal, changed };
}
/** Keys accepted as genuinely belonging to userId: their current directory keys plus every key pinned for them earlier. */
async function trusted(userId: string): Promise<Set<string>> {
  let cur: string[] = []; try { cur = (await deviceKeys(userId)).keys; } catch {}
  return new Set([...cur, ...(await pinned(userId))]);
}

/** Keys this person has agreed to send to. Apart from the pins, which also grow when a message is opened. None kept yet: the pins so far. */
const AGREED = (userId: string) => `${KEY(useSession.getState().activeId ?? 'anon')}.agreed.${userId.replace(/[^\w.-]/g, '_')}`;
/** null: the kept list is damaged. Asked like a changed key, and a Yes writes a new one. */
async function agreed(userId: string): Promise<string[] | null> { const v = await store.get(AGREED(userId)); if (!v) return pinned(userId); try { const a = JSON.parse(v); if (Array.isArray(a) && a.every(x => typeof x === 'string')) return a; } catch {} return null; }
/** Seal text to every device of the peer and every device of mine. A key of theirs not agreed to before: asked first, and a No sends nothing. keyChanged = they were asked and said yes. */
export async function encryptFor(userId: string, text: string, franked = false): Promise<{ enc: Enc; keyChanged: boolean }> {
  const fr = franked ? frank(text) : null; if (fr) text = fr.sealed;   // L1531: text and franking key go inside the box, only the commitment beside it
  const at = scope(); if (!mine) await ensureKeys(); still(at); if (!mine) throw new Error('Encryption is off');
  const me = useSession.getState().activeId;
  const known = await agreed(userId); const place = AGREED(userId); still(at);
  const peer = await deviceKeys(userId, true);
  if (!peer.seal.length) throw new Error(checkOn() ? 'Not sent: their device isn’t confirmed yet' : 'They haven’t set up encryption yet');   // never a plain copy instead
  const diff = pinDiff(known ?? [], peer.seal), changed = !known || diff.changed; still(at);
  if (changed && !(await asker.ask(KEY_CHANGED, 'Security code changed'))) throw new Error('Not sent. Their security code changed.');
  still(at); await store.set(place, JSON.stringify([...new Set([...(known ?? []), ...diff.fresh])]));
  const myPk = encodeBase64(mine.publicKey); let own: string[] = [];
  if (me) {   // my other devices: a new one is asked about too, or a key added to my account could read along
    const had = await agreed(me), spot = AGREED(me); still(at); try { own = (await deviceKeys(me, true)).seal.filter(k => k !== myPk); } catch {}
    still(at); const d = pinDiff(had ?? [], own);
    if (own.length && (!had || d.changed) && !(await asker.ask(OWN_NEW, 'New device'))) throw new Error('Not sent. A new device was added to your account.');
    still(at); if (!had || d.fresh.length || !had.includes(myPk)) await store.set(spot, JSON.stringify([...new Set([...(had ?? []), myPk, ...own])]));
    still(at);
  }
  const nonce = nacl.randomBytes(nacl.box.nonceLength); const msg = decodeUTF8(text);
  const boxes: Record<string, string> = {};
  for (const pk of [...new Set([myPk, ...peer.seal, ...own])].slice(0, 10)) boxes[pk] = encodeBase64(nacl.box(msg, nonce, decodeBase64(pk), mine.secretKey));
  return { enc: { v: 2, nonce: encodeBase64(nonce), boxes, senderKey: myPk, ...(fr ? { fc: fr.fc } : {}) }, keyChanged: changed };
}
/** Words that wait on this phone for the connection, locked with this phone's own key; null: no key here yet, so nothing is kept. */
export function lockOwn(text: string): OwnLock | null { if (!mine) return null; const n = nacl.randomBytes(nacl.box.nonceLength); return { n: encodeBase64(n), c: encodeBase64(nacl.box(decodeUTF8(text), n, mine.publicKey, mine.secretKey)) }; }
export function openOwn(l: OwnLock | undefined): string | null { if (!mine || !l) return null; try { const r = nacl.box.open(decodeBase64(l.c), decodeBase64(l.n), mine.publicKey, mine.secretKey); return r ? encodeUTF8(r) : null; } catch { return null; } }
export type OwnLock = { n: string; c: string };
/** Decrypt a message. The claimed senderKey must be a key the sender published (or we pinned) — never trusted from the payload alone. */
export async function decrypt(enc: Enc, otherUserId: string, fromMe: boolean): Promise<string | null> {
  const raw = await openRaw(enc, otherUserId, fromMe); if (raw == null) return null;
  return unfrank(raw, enc.fc)?.text ?? null;   // L1531: a franked message that doesn't match its commitment is refused
}
/** L1531: the franking key of a received message, for a proven report (null when it has none). */
export async function frankKey(enc: Enc, otherUserId: string): Promise<{ text: string; fk: string } | null> {
  if (!enc.fc) return null; const raw = await openRaw(enc, otherUserId, false); const u = raw == null ? null : unfrank(raw, enc.fc);
  return u && u.fk ? { text: u.text, fk: u.fk } : null;
}
async function openRaw(enc: Enc, otherUserId: string, fromMe: boolean): Promise<string | null> {
  try {
    const at = scope(); if (!mine) await ensureKeys(); if (!mine || !same(at)) return null;
    const myPk = encodeBase64(mine.publicKey); const nonce = decodeBase64(enc.nonce); const me = useSession.getState().activeId;
    if (enc.boxes) {
      const box = enc.boxes[myPk]; if (!box) return null;
      if (enc.senderKey !== myPk && !(await trusted(fromMe ? me ?? '' : otherUserId)).has(enc.senderKey)) return null;
      still(at); const out = nacl.box.open(decodeBase64(box), nonce, decodeBase64(enc.senderKey), mine.secretKey);
      return out ? encodeUTF8(out) : null;
    }
    if (!enc.box) return null;
    // v1: mine was sealed to one of the peer's keys; theirs must come from a key they actually published.
    const peer = await trusted(otherUserId);
    still(at); const candidates = fromMe ? [...peer] : peer.has(enc.senderKey) ? [enc.senderKey] : [];
    for (const k of candidates) { const out = nacl.box.open(decodeBase64(enc.box), nonce, decodeBase64(k), mine.secretKey); if (out) return encodeUTF8(out); }
    return null;
  } catch { return null; }
}
/** Receiving (R162, vibeloop2, vibeloop5's read): which keys speak for this person on this phone. Seeded from what this phone already
 *  trusts (the keys I agreed to send to); with no seed the first key is "first seen on this phone", never silently known. A later key that
 *  is neither seen nor agreed to is "changed": the existing note asks to compare safety numbers. Agreeing to send to it makes it known. */
const SEEN = (userId: string) => `${KEY(useSession.getState().activeId ?? 'anon')}.seen.${userId.replace(/[^\w.-]/g, '_')}`;
const list = (raw: string | null | undefined): string[] | null => { try { const v = JSON.parse(raw ?? 'null'); return Array.isArray(v) ? v.filter(x => typeof x === 'string') : null; } catch { return null; } };
export type SenderState = 'known' | 'first' | 'changed';
export async function senderState(userId: string, senderKey: string): Promise<SenderState> {
  try {
    const at = scope(); const seen = list(await store.get(SEEN(userId))); const ag = list(await store.get(AGREED(userId))) ?? []; still(at);
    if (ag.includes(senderKey) || seen?.includes(senderKey)) { if (!seen?.includes(senderKey)) await store.set(SEEN(userId), JSON.stringify([...(seen ?? ag), senderKey])); return 'known'; }
    if (!seen && !ag.length) { await store.set(SEEN(userId), JSON.stringify([senderKey])); return 'first'; }
    return 'changed';
  } catch { return 'changed'; }
}

/** Safety numbers (R162, vibeloop5's read): one number per pair of devices, made from THIS phone's own key and one device key of theirs,
 *  so a key planted in the directory can't make two phones agree: it is a device of its own in their list, which they can count, and its
 *  number matches nothing on their phone. Their phone's QR carries its own public key: scanning it checks the key itself. */
const VERIFIED = (userId: string) => `${KEY(useSession.getState().activeId ?? 'anon')}.verified.${userId.replace(/[^\w.-]/g, '_')}`;
export type SafetyDevice = { key: string; digits: string; verified: boolean };
export async function safetyNumbers(userId: string): Promise<{ myQr: string; devices: SafetyDevice[] }> {
  if (!mine) await ensureKeys(); if (!mine) throw new Error('Encryption is off');
  const myPk = encodeBase64(mine.publicKey); const theirs = (await deviceKeys(userId, true)).seal;
  if (!theirs.length) throw new Error('They haven’t set up encryption yet');
  const ok = list(await store.get(VERIFIED(userId))) ?? [];
  return { myQr: 'vlsafe:2:' + myPk, devices: theirs.map(k => ({ key: k, digits: pairDigits(myPk, k), verified: ok.includes(k) })) };
}
/** A scanned code: their phone's own key. Accepted only if it is one of their listed device keys. */
export const scannedKey = (data: string): string | null => { const m = /^vlsafe:2:([A-Za-z0-9+/]{43}=)$/.exec(data.trim()); return m ? m[1] : null; };
export async function markVerified(userId: string, keys: string[]): Promise<void> {
  const ok = list(await store.get(VERIFIED(userId))) ?? []; await store.set(VERIFIED(userId), JSON.stringify([...new Set([...ok, ...keys])]));
  await store.set(AGREED(userId), JSON.stringify([...new Set([...(list(await store.get(AGREED(userId))) ?? []), ...keys])]));
}
export async function clearVerified(userId: string): Promise<void> { await store.set(VERIFIED(userId), '[]'); }
/** 'none': nothing checked, or unknown now; 'verified': every device of theirs checked; 'changed': checked before, and a device of theirs isn't. */
export async function verifyState(userId: string): Promise<'none' | 'verified' | 'changed'> {
  const v = list(await store.get(VERIFIED(userId))) ?? []; if (!v.length) return 'none';
  let now: string[] = []; try { now = (await deviceKeys(userId)).seal; } catch { return 'none'; }
  const kept = v.filter(k => now.includes(k)); if (kept.length !== v.length) await store.set(VERIFIED(userId), JSON.stringify(kept));      // a device they removed is forgotten here too
  if (!kept.length) return 'changed';
  return now.length && now.every(k => kept.includes(k)) ? 'verified' : 'changed';
}
export const fingerprint = (pk?: string | null) => (pk ? pk.replace(/[^A-Za-z0-9]/g, '').slice(0, 24).match(/.{1,4}/g)!.join(' ') : '—');
export const myPublicKey = () => (mine ? encodeBase64(mine.publicKey) : null);

/** R164: my own devices as the server lists them, with whether each is confirmed and the code to compare on both screens. */
export type MyDevice = { deviceId: string; publicKey: string; trusted: boolean; code: string; me: boolean };
export async function myDevices(): Promise<MyDevice[]> {
  const me = useSession.getState().activeId; if (!me) return [];
  const at = scope(); if (!mine) await ensureKeys(); still(at);
  const r = await call<any[]>('GET', `/users/${me}/keys`); const mine_ = myPublicKey();
  return (r ?? []).filter(k => !String(k.deviceId).startsWith('out-')).map(k => ({ deviceId: k.deviceId, publicKey: k.publicKey, trusted: k.trusted === true, code: fingerprint(k.publicKey), me: k.publicKey === mine_ }));
}
/** Confirm another device of mine after its owner saw the same code on both screens. Signed here; the server only checks the signature. */
export async function confirmDevice(d: MyDevice): Promise<void> {
  const me = useSession.getState().activeId; const at = scope();
  if (!signer || !myDevice) { await ensureKeys(); await signing; } still(at);
  if (!me || !signer || !myDevice) throw new Error('This device can’t confirm others yet. Try again in a moment.');
  const sig = nacl.sign.detached(decodeUTF8(`vibeloop-vouch:v1:${me}:${d.deviceId}:${d.publicKey}`), signer.secretKey);
  await call('POST', `/keys/${encodeURIComponent(d.deviceId)}/vouch`, { by: myDevice, sig: encodeBase64(sig) }); dir.clear();
}

/** L1514 sealed sender: open an envelope from my mailbox with this device's key (null: not for this device, or not genuine). */
export async function openSealedEnvelope(envelope: string, serverPk: string) {
  if (!mine) await ensureKeys(); if (!mine) return null;
  return openEnvelope(mine.secretKey, envelope, serverPk, Math.floor(Date.now() / 1000));
}
/** L1514: the person's confirmed device keys that a sealed-sender envelope is addressed to (my own keys left out). */
export async function sealKeysOf(userId: string): Promise<string[]> { const me = myPublicKey(); return (await deviceKeys(userId, true)).seal.filter(k => k !== me); }

/** L541/L1514: the same key storage the sealed chats use (SecureStore on phones; a browser-wrapped localStorage entry on web). */
export const secretStore = { get: (k: string) => store.get(k), set: (k: string, v: string) => store.set(k, v) };
