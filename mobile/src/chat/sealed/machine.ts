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
let since = 0;

/** The device id is this sign-in's session id (the `sid` claim), so revoking a session removes its keys server-side. */
export function deviceIdFromToken(token: string): string | null {
  try {
    const part = token.split('.')[1]; const json = JSON.parse(globalThis.atob(part.replace(/-/g, '+').replace(/_/g, '/')));
    return typeof json.sid === 'string' ? json.sid : null;
  } catch { return null; }
}

export const sealedSupported = () => Platform.OS === 'web' && typeof WebAssembly !== 'undefined';

export async function startSealed(userId: string, token: string): Promise<boolean> {
  if (!sealedSupported()) return false;
  const deviceId = deviceIdFromToken(token); if (!deviceId) return false;
  sdk = sdk ?? await import('@matrix-org/matrix-sdk-crypto-wasm');
  await sdk.initAsync();
  // One IndexedDB store per account + device; keys never leave the browser except public halves.
  machine = await sdk.OlmMachine.initialize(new sdk.UserId(userId), new sdk.DeviceId(deviceId), `vl-sealed-${userId}-${deviceId}`);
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
  const s = await call<{ next: number; to_device: unknown[]; device_lists: { changed: string[] }; one_time_key_counts: Record<string, number> }>('GET', `/e2ee/sync?since=${since}`);
  const changed = s.device_lists.changed.map(u => new sdk!.UserId(u));
  await machine.receiveSyncChanges(JSON.stringify(s.to_device), new sdk.DeviceLists(changed, []), new Map(Object.entries(s.one_time_key_counts)), new Set());
  since = s.next;
  await pump();
}

export function stopSealed() { machine?.close?.(); machine = null; since = 0; }
