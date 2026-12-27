// Plain notes kept on this device (nothing secret): the phone's AsyncStorage behind three calls, so a rule can be tested without it.
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { Kept } from './signSkip';
export const kept: Kept = { get: k => AsyncStorage.getItem(k), set: (k, v) => AsyncStorage.setItem(k, v), remove: k => AsyncStorage.removeItem(k) };
