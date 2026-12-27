// A person's own lines for a photo (sfCustomTemplates, OFF): kept on this phone, for this account, at most ten. {time}, {date} and {city} are filled when the line is used.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount } from './api';
import { MOST_LINES } from './smartFilters';
const KEY = (who: string) => `vibeloop-own-looks:${who}`;
export const readLines = async (who: string): Promise<string[]> => { try { const v = JSON.parse((await AsyncStorage.getItem(KEY(who))) ?? '[]'); return Array.isArray(v) ? v.filter(x => typeof x === 'string').slice(0, MOST_LINES) : []; } catch { return []; } };
export const keepLines = (who: string, l: string[]) => AsyncStorage.setItem(KEY(who), JSON.stringify(l)).catch(() => {});
onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });
