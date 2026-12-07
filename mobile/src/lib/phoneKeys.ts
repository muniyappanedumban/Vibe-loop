// R153, several accounts with one mobile number (server phone_accounts.py, switch phoneAccounts). An account on a shared number
// gives this phone a key of its own: after the SMS code, the accounts this phone holds keys for can be opened with a tap.
// Kept in the phone's secure storage only, never in a backup; the server takes each key once.
import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { call } from './api';
import { useConfig } from './config';
import { dropKey, keepKey, keyOf, readKeys } from './phoneKeyList';

const NAME = 'vibeloop.phoneKeys';
const web = () => (globalThis as any).sessionStorage;
const opts = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };
const save = async (l: string[]) => { const v = JSON.stringify(l); Platform.OS === 'web' ? web()?.setItem(NAME, v) : await SecureStore.setItemAsync(NAME, v, opts); };
export const usePhoneAccounts = () => useConfig(x => (x.cfg.features as any).phoneAccounts === true);
export async function phoneKeys(): Promise<string[]> {
  try { return readKeys(Platform.OS === 'web' ? web()?.getItem(NAME) : await SecureStore.getItemAsync(NAME, opts)); } catch { return []; }   // unreadable: prove the account instead
}
/** After a sign-in, and after an account joined the number. Never in the way: without a key the person proves the account by email. */
export async function renewPhoneKey() {
  if ((useConfig.getState().cfg.features as any).phoneAccounts !== true) return;
  try {
    const { key } = await call<{ key: string | null }>('POST', '/me/phone/key'); if (!key) return;
    await save(keepKey(await phoneKeys(), key));
  } catch { /* the next sign-in asks again */ }
}
/** Signed out or removed here: it may be somebody else's phone. (A sign-in that ran out by itself keeps its key.) */
export async function dropPhoneKey(account: string) { const l = await phoneKeys(), n = dropKey(l, account); if (n.length < l.length) await save(n).catch(() => {}); }
export const keyFor = async (id: string) => keyOf(await phoneKeys(), id);
