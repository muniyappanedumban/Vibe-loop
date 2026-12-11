// L1514 sealed sender, app side (features.sealedSender, OFF). The pure crypto is sealedSenderCore.ts; this is the glue:
//  - my access key: made once per account on this phone, its hash registered; given to people I chat 1:1 with, sealed to their devices
//  - send: when I hold the peer's access key, the sealed message goes in an envelope per device through /sealed-sender/deliver
//    WITHOUT my sign-in; otherwise the normal sealed path (nothing is ever sent in the clear)
//  - receive: my mailbox is opened on this phone; a genuine message is kept here (still sealed, never plaintext at rest) and shown
//    in that person's chat; a blocked person's is dropped. The server never had the sender, so it can't sync these to my other devices.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';
import { call, useSession } from '../lib/api';
import { feature } from '../lib/config';
import { decrypt, encryptFor, openSealedEnvelope, sealKeysOf, type Enc } from './e2ee';
import { sealEnvelope } from './sealedSenderCore';
const { encodeBase64, decodeBase64 } = naclUtil;

const me = () => useSession.getState().activeId ?? '';
const AK = () => `vl.ss.ak.${me().replace(/[^\w.-]/g, '_')}`, PEERS = () => `vl.ss.peers.${me()}`, LOCAL = () => `vl.ss.msgs.${me()}`;
const on = () => feature('sealedSender');

let serverPk: string | null = null;
let cert: { cert: string; sig: string; key: string; until: number } | null = null;

async function myAccessKey(): Promise<string> {
  let k = await SecureStore.getItemAsync(AK());
  if (!k) { k = encodeBase64(nacl.randomBytes(16)); await call('PUT', '/sealed-sender/access', { accessKey: k }); await SecureStore.setItemAsync(AK(), k); }
  return k;
}
const peers = async (): Promise<Record<string, string>> => { try { return JSON.parse((await SecureStore.getItemAsync(PEERS())) || '{}'); } catch { return {}; } };

/** Give my access key to a person I chat with 1:1 (sealed to their devices, as a normal sealed message is). */
export async function shareAccess(peerId: string): Promise<void> {
  if (!on()) return; const k = await myAccessKey();
  const { enc } = await encryptFor(peerId, JSON.stringify({ ssak: k }));
  await call('POST', `/sealed-sender/share/${peerId}`, { enc });
}
/** Pick up access keys people gave me. */
export async function loadShared(): Promise<void> {
  if (!on()) return; const r = await call<{ items: { from: string; enc: Enc }[] }>('GET', '/sealed-sender/shared'); const got = await peers();
  for (const it of r.items) { const t = await decrypt(it.enc, it.from, false); try { const k = t ? JSON.parse(t).ssak : null; if (typeof k === 'string' && /^[A-Za-z0-9+/]{22}==$/.test(k)) got[it.from] = k; } catch {} }
  await SecureStore.setItemAsync(PEERS(), JSON.stringify(got));
}

/** Send a sealed text without the server learning it's from me. false: I don't hold their access key yet (use the normal path). */
export async function sendSealedSender(peerId: string, text: string): Promise<boolean> {
  if (!on()) return false; const ak = (await peers())[peerId]; if (!ak) return false;
  serverPk = serverPk ?? (await call<{ publicKey: string }>('GET', '/sealed-sender/key')).publicKey;
  const { enc } = await encryptFor(peerId, text, feature('messageFranking'));
  if (!cert || cert.key !== enc.senderKey || cert.until < Date.now()) { const c = await call<{ cert: string; sig: string }>('POST', '/sealed-sender/certificate', { senderKey: enc.senderKey }); cert = { ...c, key: enc.senderKey, until: Date.now() + 20 * 3600_000 }; }
  const inner = { v: 1 as const, cert: cert.cert, sig: cert.sig, enc };
  for (const pk of await sealKeysOf(peerId)) {
    // deliberately WITHOUT the sign-in header: the only thing that lets this through is their access key
    const r = await fetch(`${useSession.getState().apiUrl}/sealed-sender/deliver/${encodeURIComponent(peerId)}`, { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/json', 'X-Access-Key': ak }, body: JSON.stringify({ envelope: sealEnvelope(decodeBase64(pk), inner) }) });
    if (!r.ok) throw new Error(r.status === 401 ? 'Not sent: their sealed-sender key changed' : 'Not sent');
  }
  await keepMine(peerId, enc); return true;
}

export type SSMsg = { id: string; from: string; enc: Enc; at: number };
const local = async (): Promise<Record<string, SSMsg[]>> => { try { return JSON.parse((await AsyncStorage.getItem(LOCAL())) || '{}'); } catch { return {}; } };
/** Open my mailbox: genuine messages are kept on this phone under the sender (still sealed), then the server forgets them. */
export async function pollInbox(): Promise<Record<string, SSMsg[]>> {
  const store = await local(); if (!on()) return store;
  const blockedIds = new Set((await call<{ id: string }[]>('GET', '/me/blocked').catch(() => [])).map(x => x.id)); const blocked = (uid: string) => blockedIds.has(uid);   // the server never knew the sender, so the block is applied here
  serverPk = serverPk ?? (await call<{ publicKey: string }>('GET', '/sealed-sender/key')).publicKey;
  const r = await call<{ items: { id: string; envelope: string; at: number }[] }>('GET', '/sealed-sender/inbox');
  for (const it of r.items) {
    const o = await openSealedEnvelope(it.envelope, serverPk); if (!o) continue;      // another device's copy, or not genuine: left alone
    if (!blocked(o.cert.sender)) (store[o.cert.sender] ??= []).some(m => m.id === it.id) || store[o.cert.sender].push({ id: `ss_${it.id}`, from: o.cert.sender, enc: o.inner.enc as Enc, at: it.at });
    await call('DELETE', `/sealed-sender/inbox/${it.id}`).catch(() => {});
  }
  await AsyncStorage.setItem(LOCAL(), JSON.stringify(store)); return store;
}
export const sealedFrom = async (peerId: string): Promise<SSMsg[]> => (await local())[peerId] ?? [];
/** My own copy of what I sent this way (the box sealed to my key is inside), so it shows in my chat. */
export async function keepMine(peerId: string, enc: Enc): Promise<void> {
  const store = await local(); (store[peerId] ??= []).push({ id: `ss_me_${Date.now()}`, from: 'me', enc, at: Date.now() }); await AsyncStorage.setItem(LOCAL(), JSON.stringify(store));
}
