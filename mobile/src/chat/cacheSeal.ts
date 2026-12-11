// L1512 (bg vibeloop2): the offline chat cache (useChat: the last 200 messages of every chat) is sealed on the phone.
// features.sealedCache, OFF until the owner turns it on. One random 32-byte key per account in the device keychain (SecureStore, this
// device only, while unlocked); the cache is nacl.secretbox with a fresh nonce on every save. No new package.
// Web: there is no keychain (a key in localStorage would lie beside the data), so the web cache stays as it was.
// An older plain cache is still read once and sealed on the next save. Sign-out deletes the key, so a cache left behind can't be read.
import { encodeBase64, decodeBase64 } from 'tweetnacl-util';
import { PREFIX, newKey, sealWith, openWith } from './cacheSealCore';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { useConfig } from '../lib/config';

const keyName = (id: string) => `vl-chat-cache-key-${id}`;
const opts = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

export const sealOn = (): boolean => Platform.OS !== 'web' && useConfig.getState().cfg.features?.sealedCache === true;

async function key(id: string, make: boolean): Promise<Uint8Array | null> {
  const k = await SecureStore.getItemAsync(keyName(id), opts);
  if (k) return decodeBase64(k);
  if (!make) return null;
  const fresh = newKey();
  await SecureStore.setItemAsync(keyName(id), encodeBase64(fresh), opts);
  return fresh;
}

/** What goes to AsyncStorage: sealed when the switch is on (and the phone has a keychain), else the plain JSON as before. */
export async function seal(id: string, json: string): Promise<string> {
  if (!sealOn()) return json;
  const k = await key(id, true); if (!k) return json;
  return sealWith(k, json);
}

/** Back to JSON text, or null when it can't be opened (key gone: signed out on this phone, or another phone's copy). */
export async function open(id: string, raw: string): Promise<string | null> {
  if (!raw.startsWith(PREFIX)) return raw;      // an older plain cache, or the switch is off: read as before
  if (Platform.OS === 'web') return null;
  return openWith(await key(id, false), raw);
}

/** At sign-out of this account on this phone: the key goes, and with it any cache left behind. */
export async function forget(id: string): Promise<void> {
  if (Platform.OS === 'web') return;
  try { await SecureStore.deleteItemAsync(keyName(id), opts); } catch { /* nothing to forget */ }
}
