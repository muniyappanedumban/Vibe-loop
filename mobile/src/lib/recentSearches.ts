// R187 §3: recent searches kept on this device, per account; an account leaving the device takes its list with it.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount } from './api';
import { MAX_RECENT, readRecent } from './recentSearchList';

export const recentKey = (account: string | null | undefined) => `vl.search.recent.${account || '-'}`;
export const loadRecent = async (account: string | null | undefined) => readRecent(await AsyncStorage.getItem(recentKey(account)).catch(() => null));
export const saveRecent = (account: string | null | undefined, list: string[]) => AsyncStorage.setItem(recentKey(account), JSON.stringify(list.slice(0, MAX_RECENT))).catch(() => {});
export const clearRecent = (account: string | null | undefined) => AsyncStorage.removeItem(recentKey(account)).catch(() => {});

onForgetAccount(id => { clearRecent(id); });
