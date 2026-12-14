// Places looked at before: this phone's own list (lib/cityMap withSeen), one for each account. Nothing goes to the server, "Clear" empties it,
// and it goes when the account leaves this phone.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';
import { Seen, seenFrom, withSeen } from './cityMap';

const KEY = (id: string | null | undefined) => `vibeloop.placesSeen.${id ?? 'none'}`; const mine = () => KEY(useSession.getState().activeId);
onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });
export const loadSeen = (): Promise<Seen[]> => AsyncStorage.getItem(mine()).then(seenFrom).catch(() => []);
export async function addSeen(p: { id: string; name: string; kind: string; lat: number; lng: number }): Promise<Seen[]> {
  const key = mine(); const next = withSeen(await AsyncStorage.getItem(key).then(seenFrom).catch(() => []), p, Date.now()); await AsyncStorage.setItem(key, JSON.stringify(next)).catch(() => {}); return next;
}
export const clearSeen = (): Promise<void> => AsyncStorage.removeItem(mine()).catch(() => {});
