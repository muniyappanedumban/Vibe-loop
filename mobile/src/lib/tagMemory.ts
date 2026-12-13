// L1633: remembered hashtags, kept on this device per account; an account leaving the device takes its list with it.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount } from './api';
import { MAX_TAGS, readTags } from './tagMemoryList';

export const tagKey = (account: string | null | undefined) => `vl.tags.recent.${account || '-'}`;
export const loadTags = async (account: string | null | undefined) => readTags(await AsyncStorage.getItem(tagKey(account)).catch(() => null));
export const saveTags = (account: string | null | undefined, list: string[]) => AsyncStorage.setItem(tagKey(account), JSON.stringify(list.slice(0, MAX_TAGS))).catch(() => {});

onForgetAccount(id => { AsyncStorage.removeItem(tagKey(id)).catch(() => {}); });
