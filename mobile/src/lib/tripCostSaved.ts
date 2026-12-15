// Trip cost without internet: the last vehicles and prices and the chosen state, on this phone only, one for each account. Gone when the account leaves the phone.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';
import type { CostInfo } from './tripRoute';

const KEY = (id: string | null | undefined) => `vibeloop.tripCost.${id ?? 'none'}`;
onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });
export type SavedCost = { state: string; info: CostInfo };
export const loadCost = (): Promise<SavedCost | null> => AsyncStorage.getItem(KEY(useSession.getState().activeId)).then(s => { const v = s ? JSON.parse(s) : null; return v && typeof v.state === 'string' && Array.isArray(v.info?.vehicles) && Array.isArray(v.info?.states) ? v : null; }).catch(() => null);
export const saveCost = (v: SavedCost): Promise<void> => AsyncStorage.setItem(KEY(useSession.getState().activeId), JSON.stringify(v)).catch(() => {});
/** The server no longer allows it for this account: nothing is kept for later. */
export const dropCost = (): Promise<void> => AsyncStorage.removeItem(KEY(useSession.getState().activeId)).catch(() => {});
